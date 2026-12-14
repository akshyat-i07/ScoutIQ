"""Read-only scouting constraints and explanations for the similarity API."""

from datetime import date
from typing import Annotated, Literal

import numpy as np

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select, true

from scoutiq_db.models import Competition, DatasetProvider, PlayerSeasonStats, Season
from scoutiq_ingest.metrics import DEFAULT_MINUTES, METRICS

from .analysis_roles import AnalysisRole, RoleCompatibility, assess_compatibility, resolve_role, select_role
from .position_evidence import PositionEvidence, start_counts
from .dependencies import DB
from .queries import eligible_observation, filtered_performances, performance_query, serialize_performance, valuation_provider_code
from .schemas import Performance, SearchFilters
from .similarity import RANKING_WEIGHTS, InsufficientData, RankingMode, fit_space, rank_neighbors
from .similarity_dimensions import feature_ids, group_space, observed_vector


router = APIRouter(prefix="/api/v1", tags=["Similarity"])


class SimilarityFilters(BaseModel):
    profile_id: int = Field(gt=0, le=2_147_483_647)
    template: Literal["st", "wing", "cam", "cm", "cdm", "cb", "fb", "gk"] | None = None
    scope: Literal["reference_league", "pooled"] = "reference_league"
    competition_ids: list[Annotated[int, Field(gt=0, le=2_147_483_647)]] | None = Field(None, max_length=5)
    competition_id: int | None = Field(None, gt=0, le=2_147_483_647)
    club_id: int | None = Field(None, gt=0, le=2_147_483_647)
    min_age: int | None = Field(None, ge=0, le=120)
    max_age: int | None = Field(None, ge=0, le=120)
    min_value_eur: int | None = Field(None, gt=0, le=9_223_372_036_854_775_807)
    max_value_eur: int | None = Field(None, gt=0, le=9_223_372_036_854_775_807)
    min_minutes: int = Field(DEFAULT_MINUTES, ge=1, le=5000)
    valuation_as_of: date = Field(date(2025, 5, 30), ge=date(1800, 1, 1))
    top_k: int = Field(10, ge=1, le=25)
    ranking_mode: RankingMode = "pure"

    @model_validator(mode="after")
    def validate_ranges(self):
        if self.competition_ids is not None and (not self.competition_ids or self.competition_id is not None):
            raise ValueError("Select one or more leagues without also passing competition_id.")
        for lower, upper, label in (
            (self.min_age, self.max_age, "age"),
            (self.min_value_eur, self.max_value_eur, "market value"),
        ):
            if lower is not None and upper is not None and lower > upper:
                raise ValueError(f"Minimum {label} must not exceed maximum {label}.")
        return self


class FeatureDifference(BaseModel):
    metric: str
    unit: str
    reference: float
    candidate: float
    reference_scaled: float
    candidate_scaled: float
    scaled_gap: float


class Recommendation(BaseModel):
    profile: Performance
    role_compatibility: RoleCompatibility
    recorded_positions: list[str]
    position_evidence: PositionEvidence | None = None
    score: float
    style_similarity: float
    performance_similarity: float
    league_compatibility: float
    ranking_score: float
    group_agreement: dict[str, float]
    exploratory: bool
    feature_coverage: int
    similarities: list[FeatureDifference]
    differences: list[FeatureDifference]


class SimilarityResults(BaseModel):
    status: Literal["ok", "insufficient_data"] = "ok"
    reference: Performance
    template: str
    analysis_role: AnalysisRole
    scope: str
    leagues: list[str]
    candidate_leagues: list[str]
    ranking_mode: RankingMode
    ranking_weights: tuple[float, float, float]
    features: list[str] = Field(default_factory=list)
    template_features: int
    cohort_size: int = 0
    valuation_as_of: date
    valuation_provider: str | None
    warnings: list[str] = Field(default_factory=list)
    empty_reason: str | None = None
    recommendations: list[Recommendation] = Field(default_factory=list)


def explain(feature_ids, space, target, candidate, scaled):
    entries = [
        FeatureDifference(metric=METRICS[key].name, unit=METRICS[key].unit,
                          reference=target[column], candidate=candidate[column],
                          reference_scaled=space.target[index], candidate_scaled=scaled[index],
                          scaled_gap=abs(scaled[index] - space.target[index]))
        for index, (key, column) in enumerate(zip(feature_ids, space.columns))
    ]
    ordered = sorted(entries, key=lambda entry: (entry.scaled_gap, entry.metric))
    return ordered[:2], sorted(ordered[2:], key=lambda entry: (-entry.scaled_gap, entry.metric))[:2]


def reference_profile(session, profile_id):
    reference = session.execute(performance_query().where(PlayerSeasonStats.id == profile_id)).one_or_none()
    if reference is None:
        raise HTTPException(404, "Active reference profile not found.")
    return reference


@router.head("/similarity/role", response_model=AnalysisRole, include_in_schema=False)
@router.get("/similarity/role", response_model=AnalysisRole)
def similarity_role(profile_id: Annotated[int, Query(gt=0, le=2_147_483_647)], session: DB):
    """Explain the local evidence used to choose an analysis role."""
    stats = reference_profile(session, profile_id)[0]
    return resolve_role(stats, start_counts(session, [profile_id]).get(profile_id, {}))


@router.head("/similarity", response_model=SimilarityResults, include_in_schema=False)
@router.get("/similarity", response_model=SimilarityResults)
def find_similar(filters: Annotated[SimilarityFilters, Query()], session: DB):
    """Rank eligible historical profiles with cosine or experimental contextual weighting."""
    reference = reference_profile(session, filters.profile_id)
    stats, _, _, competition, season, source, _ = reference
    analysis = resolve_role(stats, start_counts(session, [stats.id]).get(stats.id, {}))
    manual = filters.template is not None
    if manual:
        override = assess_compatibility(filters.template, analysis)
        if not override.evidence:
            raise HTTPException(422, "Choose an analysis position supported by the reference profile's evidence.")
        analysis = select_role(analysis.recorded_positions, analysis.roles, override.evidence).model_copy(
            update={"position_evidence": analysis.position_evidence})
        if filters.competition_ids is None and filters.scope == "reference_league" and filters.competition_id not in (None, competition.id):
            raise HTTPException(422, "Choose pooled scope to recruit from a different league.")

    available = dict(session.execute(select(Competition.id, Competition.name).join(Season)
                                     .where(Season.label == season.label)).all())
    if filters.competition_ids is not None:
        selected = set(filters.competition_ids)
    elif filters.competition_id is not None:
        selected = {filters.competition_id}
    elif manual and filters.scope == "reference_league":
        selected = {competition.id}
    else:
        selected = set(available)
    if not selected <= available.keys():
        raise HTTPException(422, "Choose leagues available in the reference season.")

    reference_leagues = set(available) if manual and filters.competition_ids is None and filters.scope == "pooled" else selected | {competition.id}

    provider = valuation_provider_code(session)
    budget = filters.min_value_eur is not None or filters.max_value_eur is not None
    if budget and provider is None:
        raise HTTPException(409, "The configured valuation source is unavailable for budget filtering.")
    template = analysis.template
    definition = feature_ids(template) if template else ()
    weights = RANKING_WEIGHTS[filters.ranking_mode]
    result = SimilarityResults(
        reference=serialize_performance(reference), template=analysis.label, analysis_role=analysis,
        scope="pooled" if len(reference_leagues) > 1 else "reference_league",
        leagues=sorted(available[key] for key in reference_leagues),
        candidate_leagues=sorted(available[key] for key in selected),
        ranking_mode=filters.ranking_mode, ranking_weights=weights,
        template_features=len(definition), valuation_as_of=filters.valuation_as_of, valuation_provider=provider,
        warnings=["Cosine measures similarity in the selected statistics. It does not measure player quality."],
    )
    criteria = [
        Season.label == season.label, DatasetProvider.id == source.id,
        PlayerSeasonStats.minutes >= filters.min_minutes,
        Competition.id.in_(reference_leagues),
    ]
    if len(reference_leagues) > 1:
        result.warnings.append("Pooled comparisons do not adjust for league strength.")
    if filters.ranking_mode != "pure":
        result.warnings.append("Contextual ranking combines weighted style, statistical group agreement and a same-league preference.")
    if competition.id not in selected:
        result.warnings.append("The reference player's league is included for scaling only.")
    if template is None:
        result.status = "insufficient_data"
        result.empty_reason = "The source has no usable recorded position for this profile."
        return result

    if stats.minutes < filters.min_minutes:
        result.status = "insufficient_data"
        result.empty_reason = "The reference profile has fewer minutes than the selected minimum."
        return result
    if analysis.basis == "broad_fallback":
        result.status = "insufficient_data"
        result.empty_reason = analysis.explanation
        return result

    cohort = session.execute(performance_query().where(*criteria).order_by(PlayerSeasonStats.id)).all()
    positions = start_counts(session, [row[0].id for row in cohort])
    vectors, evidence = {}, {}
    for candidate, *_ in cohort:
        role = resolve_role(candidate, positions.get(candidate.id, {}))
        compatibility = assess_compatibility(template, role)
        if compatibility.eligible:
            vectors[candidate.id] = observed_vector(candidate, template)
            evidence[candidate.id] = (role.recorded_positions, compatibility, role.position_evidence)
    target = observed_vector(stats, template)
    try:
        space = fit_space(target, list(vectors.values()))
        groups = group_space(template, space)
    except InsufficientData as error:
        result.status = "insufficient_data"
        result.empty_reason = str(error)
        return result

    ids = [definition[column] for column in space.columns]
    result.features = ids
    result.cohort_size = space.reference_size
    if len(ids) < len(definition):
        result.warnings.append("Incomplete or constant features were removed for every candidate.")

    search = SearchFilters(
        club_id=filters.club_id, min_age=filters.min_age,
        max_age=filters.max_age, min_value_eur=filters.min_value_eur, max_value_eur=filters.max_value_eur,
        valuation_provider=provider if budget else None, valuation_as_of=filters.valuation_as_of if budget else None,
    )
    candidates_query, _ = filtered_performances(search)
    rows = {row[0].id: row for row in session.execute(candidates_query.where(
        *criteria, Competition.id.in_(selected), PlayerSeasonStats.player_id != stats.player_id
    ))}
    compatible = rows.keys() & vectors.keys()
    neighbours = rank_neighbors(space, ((key, rows[key][0].player_id, vectors[key]) for key in compatible),
                                stats.player_id, filters.top_k, weights=weights,
                                groups=groups, adaptive=True,
                                same_league_ids={key for key, row in rows.items() if row[3].id == competition.id})
    if not neighbours:
        if not compatible:
            result.empty_reason = "No role-compatible profiles satisfy your selected recruitment constraints."
            adjustments = []
            if selected != available.keys():
                adjustments.append("selecting additional leagues")
            if filters.club_id is not None:
                adjustments.append("removing the club filter")
            if filters.min_age is not None or filters.max_age is not None:
                adjustments.append("widening the age range")
            if budget:
                adjustments.append("widening the market-value range")
            if adjustments:
                result.empty_reason += " Consider " + " or ".join(adjustments) + "."
        elif not any(np.isfinite(vectors[key][space.columns]).all() for key in compatible):
            result.empty_reason = "Role-compatible profiles lack enough observed statistics for this comparison."
        else:
            result.empty_reason = "Role-compatible profiles differ too much statistically to show a defensible comparison."
    if len(neighbours) < filters.top_k:
        result.warnings.append("Fewer profiles passed the role, statistics and recruitment checks than the requested maximum.")
    if provider and neighbours and not budget:
        observation = eligible_observation(provider, filters.valuation_as_of)
        winners = performance_query().outerjoin(observation, true()).add_columns(
            observation.c.amount_eur, observation.c.observed_on
        ).where(PlayerSeasonStats.id.in_([entry.profile_id for entry in neighbours]))
        rows.update({row[0].id: row for row in session.execute(winners)})
    for entry in neighbours:
        similar, different = explain(ids, space, target, vectors[entry.profile_id], entry.scaled)
        recorded, compatibility, historical = evidence[entry.profile_id]
        result.recommendations.append(Recommendation(
            profile=serialize_performance(rows[entry.profile_id]), score=entry.score,
            recorded_positions=recorded, role_compatibility=compatibility,
            position_evidence=historical,
            style_similarity=entry.style_similarity, performance_similarity=entry.performance_similarity,
            league_compatibility=entry.league_compatibility, ranking_score=entry.ranking_score,
            group_agreement=dict(entry.group_agreement),
            exploratory=entry.exploratory,
            feature_coverage=len(ids), similarities=similar, differences=different,
        ))
    return result

"""Deterministic recruitment over the historical scouting cohort."""
from bisect import bisect_left, bisect_right
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import select, true

from scoutiq_db.models import Competition, PlayerSeasonStats, Season
from scoutiq_ingest.metrics import DEFAULT_MINUTES, METRICS, TEMPLATES, percentile_from_counts
from .analysis_roles import RoleCompatibility, assess_compatibility, resolve_role
from .dependencies import DB
from .position_evidence import PositionEvidence, start_counts
from .queries import eligible_observation, filtered_performances, performance_query, serialize_performance, valuation_provider_code
from .schemas import Performance, SearchFilters
from .similarity_dimensions import MIN_DENOMINATORS

router = APIRouter(prefix="/api/v1/recruitment", tags=["Recruitment"])
MIN_COHORT = 5
Family = Literal["st", "wing", "cam", "cm", "cdm", "cb", "fb", "gk"]
Id = Annotated[int, Field(strict=True, gt=0, le=2_147_483_647)]
Age = Annotated[int, Field(strict=True, ge=0, le=120)]
Euro = Annotated[int, Field(strict=True, gt=0, le=9_007_199_254_740_991)]
Priority = Annotated[int, Field(strict=True, ge=0, le=4)]

# Distinct measured signals within each family. Metrics in each tuple are equally weighted.
ATTRIBUTES = {
    "st": {"Finishing": ("finishing",), "Goal threat": ("npxg",), "Aerial ability": ("aerial",),
           "Chance creation": ("xag", "keys"), "Ball carrying": ("carries",)},
    "wing": {"Dribbling": ("takeons", "takeon_pct"), "Ball progression": ("carries", "progress"),
             "Chance creation": ("xag", "keys"), "Crossing": ("box_crosses",), "Goal threat": ("npxg",),
             "Possession retention": ("dispossessed",)},
    "cam": {"Creativity": ("xag", "keys"), "Through passing": ("through",),
            "Ball progression": ("progress", "carries"), "Dribbling": ("takeons", "takeon_pct"),
            "Goal threat": ("npxg",), "Possession retention": ("dispossessed",)},
    "cm": {"Passing quality": ("pass_pct",), "Ball progression": ("progress", "carries"),
           "Creativity": ("xag", "keys"), "Possession retention": ("dispossessed",),
           "Defensive contribution": ("tackles_won", "interceptions"), "Goal threat": ("npxg",)},
    "cdm": {"Ball recovery": ("recoveries",), "Tackling": ("tackles_won",), "Interceptions": ("interceptions",),
            "Distribution": ("pass_pct", "progress"), "Possession retention": ("dispossessed",),
            "Aerial ability": ("aerial",)},
    "cb": {"Defensive contribution": ("tackles_won", "interceptions"), "Aerial ability": ("aerial",),
           "Ball progression": ("progress", "carries"), "Passing quality": ("pass_pct",),
           "Clearances": ("clearances",), "Possession retention": ("dispossessed",)},
    "fb": {"Defensive contribution": ("tackles_won", "interceptions"), "Ball progression": ("progress", "carries"),
           "Crossing": ("box_crosses",), "Chance creation": ("xag", "keys"), "Dribbling": ("takeons", "takeon_pct"),
           "Passing quality": ("pass_pct",)},
    "gk": {"Shot stopping": ("psxg",), "Distribution": ("launched",), "Sweeping": ("sweeps",),
           "Cross handling": ("crosses_stopped",)},
}


class RecruitmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    position: Family
    priorities: dict[str, Priority] = Field(min_length=1, max_length=6)
    season: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)] = "2024-25"
    competition_ids: list[Id] | None = Field(None, min_length=1, max_length=20)
    club_id: Id | None = None
    nationality: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] | None = None
    min_age: Age | None = None
    max_age: Age | None = None
    min_value_eur: Euro | None = None
    max_value_eur: Euro | None = None
    min_minutes: Annotated[int, Field(strict=True, ge=1, le=5000)] = DEFAULT_MINUTES
    valuation_as_of: date | None = Field(None, ge=date(1800, 1, 1))
    limit: Annotated[int, Field(strict=True, ge=1, le=25)] = 10

    @model_validator(mode="after")
    def validate_requirements(self):
        if set(self.priorities) - ATTRIBUTES[self.position].keys():
            raise ValueError("Choose attributes available for the selected position.")
        if not any(self.priorities.values()):
            raise ValueError("Set at least one nonzero attribute priority.")
        if self.competition_ids and len(set(self.competition_ids)) != len(self.competition_ids):
            raise ValueError("Select each league at most once.")
        for low, high, name in ((self.min_age, self.max_age, "age"),
                                (self.min_value_eur, self.max_value_eur, "market value")):
            if low is not None and high is not None and low > high:
                raise ValueError(f"Minimum {name} must not exceed maximum {name}.")
        return self


class MetricDefinition(BaseModel):
    key: str
    name: str
    unit: str
    formula: str
    direction: Literal["higher", "lower"]


class AttributeDefinition(BaseModel):
    name: str
    metrics: list[MetricDefinition]


class PositionDefinition(BaseModel):
    label: str
    attributes: list[AttributeDefinition]


class RecruitmentOptions(BaseModel):
    positions: dict[str, PositionDefinition]
    seasons: list[str]


class MetricScore(BaseModel):
    key: str
    name: str
    unit: str
    value: float
    percentile: float
    reference_count: int


class AttributeScore(BaseModel):
    name: str
    score: float
    weight: float
    metrics: list[MetricScore]


class RecruitmentRecommendation(BaseModel):
    profile: Performance
    score: float
    position_evidence: PositionEvidence | None
    compatibility: RoleCompatibility
    attributes: list[AttributeScore]
    strongest: str
    weakest: str
    observed_metrics: int


class RecruitmentResults(BaseModel):
    position: Family
    season: str
    leagues: list[str]
    min_cohort_minutes: int
    cohort_size: int
    candidate_count: int = 0
    scored_count: int = 0
    incomplete_count: int = 0
    weights: dict[str, float]
    valuation_as_of: date
    valuation_provider: str | None
    warnings: list[str]
    empty_reason: str | None = None
    recommendations: list[RecruitmentRecommendation] = Field(default_factory=list)


def normalized_weights(priorities):
    total = sum(priorities.values())
    return {key: value / total for key, value in sorted(priorities.items()) if value}


def observed_values(profile, keys):
    fields = profile.metric_observations or {}
    return {key: METRICS[key].value(fields, profile.minutes) for key in keys
            if key not in MIN_DENOMINATORS or (fields.get(MIN_DENOMINATORS[key][0]) or 0) >= MIN_DENOMINATORS[key][1]}


def metric_percentile(value, ordered, direction):
    lower = bisect_left(ordered, value)
    tied = bisect_right(ordered, value) - lower
    return float(percentile_from_counts(lower, tied, len(ordered), direction))


def calculate_score(values, references, attributes, weights):
    scores = []
    for name, weight in weights.items():
        if any(values.get(key) is None for key in attributes[name]):
            return None
        metrics = [
            MetricScore(key=key, name=METRICS[key].name, unit=METRICS[key].unit, value=float(values[key]),
                        percentile=metric_percentile(values[key], references[key], METRICS[key].direction),
                        reference_count=len(references[key]))
            for key in attributes[name]
        ]
        scores.append(AttributeScore(name=name, score=sum(m.percentile for m in metrics)/len(metrics),
                                     weight=weight, metrics=metrics))
    return sum(s.score*s.weight for s in scores), scores


@router.get("/options", response_model=RecruitmentOptions)
@router.head("/options", response_model=RecruitmentOptions, include_in_schema=False)
def recruitment_options(session: DB):
    return RecruitmentOptions(
        positions={family: PositionDefinition(label=TEMPLATES[family][0], attributes=[
            AttributeDefinition(name=name, metrics=[
                MetricDefinition(key=key, name=METRICS[key].name, unit=METRICS[key].unit, formula=METRICS[key].formula,
                                 direction=METRICS[key].direction)
                for key in keys]) for name, keys in attrs.items()])
                   for family, attrs in ATTRIBUTES.items()},
        seasons=list(session.scalars(select(Season.label).distinct().order_by(Season.label.desc()))),
    )


@router.post("/search", response_model=RecruitmentResults)
def recruitment_search(requirements: RecruitmentRequest, session: DB):
    """Rank a role-compatible historical population using user-weighted percentiles."""
    q = requirements
    seasons = session.execute(select(Competition.id, Competition.name, Season.ends_on)
                              .join(Season).where(Season.label == q.season)).all()
    if not seasons:
        raise HTTPException(422, "Choose an available historical season.")
    available = {r.id:r.name for r in seasons}
    leagues = set(q.competition_ids or available)
    if not leagues <= available.keys():
        raise HTTPException(422, "Choose leagues available in the selected season.")
    cutoff = q.valuation_as_of or max(r.ends_on for r in seasons)
    budget = q.min_value_eur is not None or q.max_value_eur is not None
    provider = valuation_provider_code(session)
    if budget and provider is None:
        raise HTTPException(409, "The configured valuation source is unavailable.")
    cohort_min = max(DEFAULT_MINUTES, q.min_minutes)
    weights = normalized_weights(q.priorities)
    attrs = ATTRIBUTES[q.position]
    keys = sorted({key for name in weights for key in attrs[name]})
    scope = (Season.label == q.season, Competition.id.in_(leagues))
    # Candidate minutes may be lower by request. The comparison cohort always meets its evidence floor.
    rows = session.execute(performance_query().where(*scope, PlayerSeasonStats.minutes >= q.min_minutes)).all()
    starts = start_counts(session, [row[0].id for row in rows]) if rows else {}
    evidence, observations = {}, {}
    references = {key: [] for key in keys}
    cohort_size = 0
    for stats, *_ in rows:
        role = resolve_role(stats, starts.get(stats.id, {}))
        compatibility = assess_compatibility(q.position, role)
        if not compatibility.eligible:
            continue
        evidence[stats.id] = role.position_evidence, compatibility
        values = observations[stats.id] = observed_values(stats, keys)
        if stats.minutes >= cohort_min:
            cohort_size += 1
            for key in keys:
                if values.get(key) is not None:
                    references[key].append(values[key])
    warnings = ["Every active metric needs an observed value. The statistics represent whole club-season profiles.",
                "Market values are historical estimates. Scores express fit with your selected statistical priorities."]
    if len(leagues) > 1:
        warnings.append("Pooled percentiles do not adjust for verified league strength.")
    result = RecruitmentResults(position=q.position, season=q.season, leagues=sorted(available[k] for k in leagues),
                                min_cohort_minutes=cohort_min, cohort_size=cohort_size, weights=weights,
                                valuation_as_of=cutoff, valuation_provider=provider, warnings=warnings)
    if any(len(series) < max(MIN_COHORT, (cohort_size + 1)//2) for series in references.values()):
        result.empty_reason = "The position cohort has too few observed values for at least one selected metric."
        return result
    for series in references.values():
        series.sort()
    criteria = SearchFilters(club_id=q.club_id, nationality=q.nationality, min_age=q.min_age, max_age=q.max_age,
                             min_minutes=q.min_minutes, min_value_eur=q.min_value_eur, max_value_eur=q.max_value_eur,
                             valuation_provider=provider if budget else None, valuation_as_of=cutoff if budget else None)
    candidates, _ = filtered_performances(criteria)
    eligible = session.execute(candidates.where(*scope, PlayerSeasonStats.id.in_(evidence))).all()
    result.candidate_count = len(eligible)
    scored = []
    for row in eligible:
        computed = calculate_score(observations[row[0].id], references, attrs, weights)
        if computed is not None:
            score, attributes = computed
            scored.append((score, row, attributes))
    result.incomplete_count = len(eligible) - len(scored)
    result.scored_count = len(scored)
    if not scored:
        result.empty_reason = ("Position-compatible candidates lack complete evidence for the active attributes."
                               if eligible else "No position-compatible profiles meet the selected recruitment constraints.")
        return result
    scored.sort(key=lambda entry: (-entry[0], -entry[1][0].minutes, entry[1][0].id))
    seen = set()
    winners = []
    for entry in scored:
        identity = entry[1][0].player_id
        if identity not in seen:
            winners.append(entry)
            seen.add(identity)
            if len(winners) == q.limit:
                break
    valuations = {}
    if not budget and provider:
        observation = eligible_observation(provider, cutoff)
        valuations = {row[0].id: row for row in session.execute(
            performance_query().outerjoin(observation, true()).add_columns(observation.c.amount_eur, observation.c.observed_on)
            .where(PlayerSeasonStats.id.in_([row[0].id for _, row, _ in winners])))}
    for score, row, attributes in winners:
        profile_id = row[0].id
        historical, compatibility = evidence[profile_id]
        ranked = sorted(attributes, key=lambda item: (item.score, item.name))
        result.recommendations.append(RecruitmentRecommendation(
            profile=serialize_performance(valuations.get(profile_id, row)), score=score,
            position_evidence=historical, compatibility=compatibility, attributes=attributes,
            strongest=ranked[-1].name, weakest=ranked[0].name,
            observed_metrics=len(keys),
        ))
    return result

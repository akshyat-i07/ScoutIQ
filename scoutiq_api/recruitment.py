"""Deterministic recruitment over the historical scouting cohort."""
from bisect import bisect_left, bisect_right
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import select, true

from scoutiq_db.models import Competition, PlayerSeasonStats, Season
from scoutiq_ingest.matching import normalize
from scoutiq_ingest.metrics import DEFAULT_MINUTES, METRICS, TEMPLATES, percentile_from_counts
from .analysis_roles import RoleCompatibility, assess_compatibility, resolve_role
from .comparison import metric_value
from .dependencies import DB
from .position_evidence import PositionEvidence, start_counts
from .queries import eligible_observation, filtered_performances, performance_query, serialize_performance, valuation_provider_code
from .schemas import ComparisonAnalysis, ComparisonMetric, Performance, SearchFilters
from .similarity_dimensions import MIN_DENOMINATORS

router = APIRouter(prefix="/api/v1/recruitment", tags=["Recruitment"])
MIN_COHORT = 5
Family = Literal["st", "wing", "cam", "cm", "cdm", "cb", "fb", "gk"]
Id = Annotated[int, Field(strict=True, gt=0, le=2_147_483_647)]
Age = Annotated[int, Field(strict=True, ge=0, le=120)]
Euro = Annotated[int, Field(strict=True, ge=0, le=9_007_199_254_740_991)]
Priority = Annotated[int, Field(strict=True, ge=0, le=4)]

# Distinct measured signals within each family. Metrics in each tuple are equally weighted.
ATTRIBUTES = {
    "st": {"Finishing": ("finishing",), "Goal threat": ("npxg",), "Aerial ability": ("aerial",),
           "Chance creation": ("xag", "keys"), "Ball carrying": ("carries",), "Goalscoring output": ("npg",)},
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

LABELS = {"Finishing": "Finishing overperformance", "Possession retention": "Dispossession avoidance",
          "Passing quality": "Pass completion", "Sweeping": "Sweeping activity", "Crossing": "Crosses into the box"}

# Opt-in extensions refer to the existing definitions by source family.
EXTENSIONS = {
    "st": {"Interceptions": "cdm", "Defensive contribution": "cb"},
    "wing": {"Aerial ability": "st", "Goalscoring output": "st"},
    "cam": {"Goalscoring output": "st", "Finishing": "st"},
    "cm": {"Goalscoring output": "st", "Dribbling": "wing"},
    "cdm": {"Goalscoring output": "st", "Goal threat": "st", "Creativity": "cm"},
    "cb": {"Goalscoring output": "st", "Goal threat": "st", "Chance creation": "wing"},
    "fb": {"Goalscoring output": "st", "Goal threat": "st", "Aerial ability": "st"},
    "gk": {},
}


def compatible_attributes(family):
    return {**ATTRIBUTES[family], **{name: ATTRIBUTES[source][name]
                                   for name, source in EXTENSIONS[family].items()}}

LIMITATIONS = {
    "Finishing": "Goals above expected per 90 depend on shot quality and the observed season sample.",
    "Goalscoring output": "Non-penalty goals per 90 are correlated with goal threat. Prioritize each deliberately.",
    "Possession retention": "Dispossessions per 90 capture one type of turnover and depend on possession opportunities.",
    "Passing quality": "Completion share does not adjust for pass difficulty or direction.",
    "Sweeping": "Counts actions outside the area. It does not assess their effectiveness.",
    "Crossing": "Counts deliveries into the box. It does not measure completion percentage.",
    "Aerial ability": "Aerial win percentage can be volatile at low duel volumes.",
    "Defensive contribution": "Defensive action volume depends on team and opponent opportunities.",
    "Chance creation": "Expected assisted goals and key passes can reflect the same chances.",
}

def attribute_label(family, name):
    return "Long-pass completion" if family == "gk" and name == "Distribution" else LABELS.get(name, name)


class RecruitmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    position: Family
    priorities: dict[str, Priority] = Field(min_length=1, max_length=max(
        len(compatible_attributes(family)) for family in ATTRIBUTES))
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
    offset: Annotated[int, Field(strict=True, ge=0, le=100_000)] = 0
    player_query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)] | None = None
    include_analysis: bool = False
    sort: Literal["score", "score_asc", "age_asc", "age_desc", "value_asc", "value_desc",
                  "minutes", "minutes_asc", "name", "name_desc", "attribute_asc", "attribute_desc"] = "score"
    sort_attribute: Annotated[str, StringConstraints(max_length=80)] | None = None

    @model_validator(mode="after")
    def validate_requirements(self):
        if self.sort.startswith("attribute") and not self.priorities.get(self.sort_attribute or ""):
            raise ValueError("Sort by an attribute scored in this search.")
        if set(self.priorities) - compatible_attributes(self.position).keys():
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
    label: str
    limitation: str | None = None
    metrics: list[MetricDefinition]
    additional: bool = False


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
    rank: int
    exposure: dict[str, float] = Field(default_factory=dict)
    analysis: ComparisonAnalysis | None = None


class ExclusionCounts(BaseModel):
    missing: int = 0
    exposure: int = 0
    both: int = 0


class UnscoredProfile(BaseModel):
    profile: Performance
    reasons: dict[str, list[str]]


class RecruitmentResults(BaseModel):
    position: Family
    season: str
    leagues: list[str]
    min_cohort_minutes: int
    cohort_size: int
    candidate_count: int = 0
    hard_filtered_count: int = 0
    scored_count: int = 0
    incomplete_count: int = 0
    total_ranked: int = 0
    matching_ranked: int = 0
    exclusions: ExclusionCounts = Field(default_factory=ExclusionCounts)
    exclusions_by_attribute: dict[str, ExclusionCounts] = Field(default_factory=dict)
    unscored_matches: list[UnscoredProfile] = Field(default_factory=list)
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


def exclusion_reasons(profile, attrs, weights, values):
    fields = profile.metric_observations or {}
    reasons = {}
    for name in weights:
        codes = set()
        for key in attrs[name]:
            if values.get(key) is None:
                # A recorded zero denominator is insufficient exposure; an
                # absent operand is missing evidence.
                observed = all(fields.get(column) is not None for column in METRICS[key].columns)
                codes.add("exposure" if key in MIN_DENOMINATORS and observed else "missing")
        if codes:
            reasons[name] = sorted(codes)
    return reasons


def count_exclusion(counts, reasons):
    category = "both" if len(reasons) == 2 else next(iter(reasons))
    setattr(counts, category, getattr(counts, category) + 1)


EXPOSURE_LABELS = {
    "Sh": "Shots attempted", "G-PK": "Non-penalty goals", "npxG": "Non-penalty xG",
    "Won": "Aerial duels won", "Lost_stats_misc": "Aerial duels lost",
    "Att_stats_possession": "Take-ons attempted", "Succ": "Successful take-ons",
    "Att": "Passes attempted", "Cmp": "Completed passes", "SoTA": "Shots on target faced",
    "Att_stats_keeper_adv": "Long passes attempted", "Cmp_stats_keeper_adv": "Long passes completed",
    "Opp": "Cross opportunities", "Stp": "Crosses stopped",
}


def exposure_details(profile):
    fields = profile.metric_observations or {}
    result = {name: fields[key] for key, name in EXPOSURE_LABELS.items() if fields.get(key) is not None}
    if fields.get("Won") is not None and fields.get("Lost_stats_misc") is not None:
        result["Total aerial duels"] = fields["Won"] + fields["Lost_stats_misc"]
    return result


def player_analysis(row, result, radar_references):
    name, broad, keys = TEMPLATES[result.position]
    stats = row[0]
    observations = observed_values(stats, keys.split())
    metrics = []
    for key, series in radar_references.items():
        metric = METRICS[key]
        item = metric_value(key, stats)
        value = observations.get(key)
        if value is not None and metric.direction != "context" and len(series) >= MIN_COHORT and series[0] != series[-1]:
            item.percentile = metric_percentile(value, series, metric.direction)
        metrics.append(ComparisonMetric(id=key, name=metric.name, unit=metric.unit, category=metric.category,
                                        description=metric.description, direction=metric.direction,
                                        reference_count=len(series), radar=item.percentile is not None, values=[item]))
    return ComparisonAnalysis(template=name, position=broad, competitions=result.leagues,
                              reference_count=result.cohort_size, minimum_minutes=result.min_cohort_minutes,
                              season=result.season, provider=row[5].code, warnings=[], metrics=metrics)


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
            AttributeDefinition(name=name, label=attribute_label(family, name), additional=name in EXTENSIONS[family],
                limitation=("Completion of launched passes describes one part of distribution."
                            if family == "gk" and name == "Distribution" else LIMITATIONS.get(name)), metrics=[
                MetricDefinition(key=key, name=METRICS[key].name, unit=METRICS[key].unit, formula=METRICS[key].formula,
                                 direction=METRICS[key].direction)
                for key in keys]) for name, keys in attrs.items()])
                   for family in ATTRIBUTES for attrs in [compatible_attributes(family)]},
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
    attrs = compatible_attributes(q.position)
    keys = sorted({key for name in weights for key in attrs[name]})
    scope = (Season.label == q.season, Competition.id.in_(leagues))
    # Candidate minutes may be lower by request. The comparison cohort always meets its evidence floor.
    rows = session.execute(performance_query().where(*scope, PlayerSeasonStats.minutes >= q.min_minutes)).all()
    starts = start_counts(session, [row[0].id for row in rows]) if rows else {}
    evidence, observations = {}, {}
    references = {key: [] for key in keys}
    radar_references = {key: [] for key in TEMPLATES[q.position][2].split()} if q.include_analysis else {}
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
            if radar_references:
                for key, value in observed_values(stats, radar_references).items():
                    if value is not None:
                        radar_references[key].append(value)
    warnings = ["Every active metric needs an observed value. The statistics represent whole club-season profiles.",
                "Market values are historical estimates. Scores express fit with your selected statistical priorities."]
    if len(leagues) > 1:
        warnings.append("Pooled percentiles do not adjust for verified league strength.")
    result = RecruitmentResults(position=q.position, season=q.season, leagues=sorted(available[k] for k in leagues),
                                min_cohort_minutes=cohort_min, cohort_size=cohort_size, weights=weights,
                                valuation_as_of=cutoff, valuation_provider=provider, warnings=warnings)
    criteria = SearchFilters(club_id=q.club_id, nationality=q.nationality, min_age=q.min_age, max_age=q.max_age,
                             min_minutes=q.min_minutes, min_value_eur=q.min_value_eur, max_value_eur=q.max_value_eur,
                             valuation_provider=provider if budget else None, valuation_as_of=cutoff if budget else None)
    candidates, _ = filtered_performances(criteria)
    hard_filtered = session.execute(candidates.where(*scope)).all()
    result.hard_filtered_count = len(hard_filtered)
    eligible = [row for row in hard_filtered if row[0].id in evidence]
    result.candidate_count = len(eligible)
    if any(len(series) < max(MIN_COHORT, (cohort_size + 1)//2) for series in references.values()):
        result.empty_reason = "The position cohort has too few observed values for at least one selected metric."
        return result
    additional_keys = {key for name in weights if name in EXTENSIONS[q.position] for key in attrs[name]}
    if any(len(set(references[key])) < 2 for key in additional_keys):
        result.empty_reason = "An additional metric has no variation in this position cohort, so it cannot rank these players."
        return result
    for series in references.values():
        series.sort()
    for series in radar_references.values():
        series.sort()
    scored = []
    player_query = normalize(q.player_query or "")
    for row in eligible:
        computed = calculate_score(observations[row[0].id], references, attrs, weights)
        if computed is not None:
            score, attributes = computed
            scored.append((score, row, attributes))
        else:
            reasons = exclusion_reasons(row[0], attrs, weights, observations[row[0].id])
            count_exclusion(result.exclusions, {reason for reasons_for_attr in reasons.values()
                                                for reason in reasons_for_attr})
            for name, codes in reasons.items():
                count_exclusion(result.exclusions_by_attribute.setdefault(name, ExclusionCounts()), set(codes))
            if player_query and player_query in normalize(row[1].display_name) and len(result.unscored_matches) < q.limit:
                result.unscored_matches.append(UnscoredProfile(profile=serialize_performance(row), reasons=reasons))
    result.incomplete_count = len(eligible) - len(scored)
    result.scored_count = len(scored)
    if not scored:
        result.empty_reason = ("Position-compatible candidates lack complete evidence for the active attributes."
                               if eligible else "No position-compatible profiles meet the selected recruitment constraints.")
        return result
    scored.sort(key=lambda entry: (-entry[0], -entry[1][0].minutes, entry[1][0].id))
    seen = set()
    ranked_players = []
    for entry in scored:
        identity = entry[1][0].player_id
        if identity not in seen:
            ranked_players.append(entry)
            seen.add(identity)
    result.total_ranked = len(ranked_players)
    matching = [(i, entry) for i, entry in enumerate(ranked_players, 1)
                if not player_query or player_query in normalize(entry[1][1].display_name)]
    result.matching_ranked = len(matching)
    valuations = {}
    if q.sort.startswith("value") and not budget and provider and matching:
        observation = eligible_observation(provider, cutoff)
        valuations = {row[0].id: row for row in session.execute(
            performance_query().outerjoin(observation, true()).add_columns(observation.c.amount_eur, observation.c.observed_on)
            .where(PlayerSeasonStats.id.in_([entry[1][0].id for _, entry in matching])))}

    def sort_key(item):
        rank, (score, row, attributes) = item
        if q.sort in {"name", "name_desc"}:
            return normalize(row[1].display_name), -rank if q.sort == "name_desc" else rank
        if q.sort == "score_asc":
            return score
        if q.sort == "minutes":
            return -row[0].minutes
        if q.sort == "minutes_asc":
            return row[0].minutes
        if q.sort.startswith("attribute"):
            value = next((attribute.score for attribute in attributes if attribute.name == q.sort_attribute), None)
        elif q.sort.startswith("age"):
            value = row[4].ends_on.year - row[1].birth_year if row[1].birth_year is not None else None
        else:
            enriched = valuations.get(row[0].id, row)
            value = enriched[7] if len(enriched) > 7 else None
        return value is None, (-value if q.sort.endswith("_desc") else value) if value is not None else 0

    if q.sort != "score":
        matching.sort(key=sort_key, reverse=q.sort == "name_desc")
    winners = matching[q.offset:q.offset + q.limit]
    if not winners:
        result.empty_reason = ("No ranked players match this name." if not matching
                               else "There are no ranked players on this page.")
        return result
    if not budget and provider and not valuations:
        observation = eligible_observation(provider, cutoff)
        valuations = {row[0].id: row for row in session.execute(
            performance_query().outerjoin(observation, true()).add_columns(observation.c.amount_eur, observation.c.observed_on)
            .where(PlayerSeasonStats.id.in_([entry[1][0].id for _, entry in winners])))}
    for rank, (score, row, attributes) in winners:
        profile_id = row[0].id
        historical, compatibility = evidence[profile_id]
        ranked = sorted(attributes, key=lambda item: (item.score, item.name))
        result.recommendations.append(RecruitmentRecommendation(
            profile=serialize_performance(valuations.get(profile_id, row)), score=score,
            position_evidence=historical, compatibility=compatibility, attributes=attributes,
            strongest=ranked[-1].name, weakest=ranked[0].name,
            observed_metrics=len(keys), rank=rank, exposure=exposure_details(row[0]),
            analysis=player_analysis(row, result, radar_references) if q.include_analysis else None,
        ))
    return result

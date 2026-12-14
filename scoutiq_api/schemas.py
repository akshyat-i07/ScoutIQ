from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class SearchFilters(BaseModel):
    q: str | None = Field(default=None, min_length=1, max_length=100)
    club_id: int | None = Field(default=None, gt=0, le=2_147_483_647)
    competition_id: int | None = Field(default=None, gt=0, le=2_147_483_647)
    season_id: int | None = Field(default=None, gt=0, le=2_147_483_647)
    position: Literal["goalkeeper", "defender", "midfielder", "forward", "unknown"] | None = None
    nationality: str | None = Field(default=None, min_length=1, max_length=80)
    min_minutes: int | None = Field(default=None, ge=0, le=2_147_483_647)
    min_birth_year: int | None = Field(default=None, ge=1800, le=2100)
    max_birth_year: int | None = Field(default=None, ge=1800, le=2100)
    min_age: int | None = Field(default=None, ge=0, le=120)
    max_age: int | None = Field(default=None, ge=0, le=120)
    min_value_eur: int | None = Field(default=None, gt=0, le=9_223_372_036_854_775_807)
    max_value_eur: int | None = Field(default=None, gt=0, le=9_223_372_036_854_775_807)
    valuation_provider: str | None = Field(default=None, min_length=1, max_length=64)
    valuation_as_of: date | None = Field(default=None, ge=date(1800, 1, 1))
    sort: Literal["name", "minutes", "goals", "age", "value_asc", "value_desc"] = "name"
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=100_000)

    @model_validator(mode="after")
    def validate_filter_combinations(self):
        if (self.min_birth_year is not None and self.max_birth_year is not None
                and self.min_birth_year > self.max_birth_year):
            raise ValueError("Minimum birth year must not exceed maximum birth year.")
        scope = (self.valuation_provider, self.valuation_as_of)
        uses_values = self.min_value_eur is not None or self.max_value_eur is not None or self.sort in {"value_asc", "value_desc"}
        if self.min_value_eur is not None and self.max_value_eur is not None and self.min_value_eur > self.max_value_eur:
            raise ValueError("Minimum market value must not exceed maximum market value.")
        if self.min_age is not None and self.max_age is not None and self.min_age > self.max_age:
            raise ValueError("Minimum age must not exceed maximum age.")
        if (uses_values or any(value is not None for value in scope)) and not all(value is not None for value in scope):
            raise ValueError("Valuation filters and sorting require a provider and cutoff.")
        return self


class PlayerSummary(BaseModel):
    id: int
    display_name: str
    birth_year: int | None
    nationality: str | None


class EligibleValuation(BaseModel):
    observed_on: date
    amount_eur: int


class Performance(BaseModel):
    profile_id: int
    player: PlayerSummary
    club_id: int
    club: str
    competition_id: int
    competition: str
    season_id: int
    season: str
    approximate_age: int | None = None
    provider: str
    release: str
    position: str
    minutes: int
    goals: int | None
    assists: int | None
    expected_goals: float | None
    goals_per90: float | None
    assists_per90: float | None
    expected_goals_per90: float | None
    eligible_valuation: EligibleValuation | None = None


class SearchPage(BaseModel):
    total: int
    limit: int
    offset: int
    results: list[Performance]


class ComparisonTemplate(BaseModel):
    id: str
    name: str
    position: str


class ScoutingClub(BaseModel):
    id: int
    name: str
    competition_id: int
    competition: str


class DatasetMetadata(BaseModel):
    valuation_provider: str | None
    valuation_as_of: date
    comparison_templates: list[ComparisonTemplate]
    comparison_min_minutes: int
    scouting_clubs: list[ScoutingClub]


class PlayerProfile(BaseModel):
    player: PlayerSummary
    performances: list[Performance]
    profile_metrics: dict[int, list["MetricValue"]] = Field(default_factory=dict)


class MetricValue(BaseModel):
    id: str
    name: str
    unit: str
    category: str
    description: str
    value: float | None
    total: float | None = None
    percentile: float | None = None


class ComparisonMetric(BaseModel):
    id: str
    name: str
    unit: str
    category: str
    description: str
    direction: Literal["higher", "lower", "context"]
    reference_count: int
    radar: bool
    values: list[MetricValue]


class ComparisonAnalysis(BaseModel):
    template: str
    position: str
    competitions: list[str]
    reference_count: int
    minimum_minutes: int
    season: str
    provider: str
    warnings: list[str]
    metrics: list[ComparisonMetric]


class Valuation(BaseModel):
    provider: str
    release: str
    observed_on: date
    amount_eur: int


class ValuationHistory(BaseModel):
    player_id: int
    observations: list[Valuation]


class ShortlistItem(BaseModel):
    player: PlayerSummary
    added_at: datetime


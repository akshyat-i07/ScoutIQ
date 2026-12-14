"""Queries and presentation mapping for PostgreSQL-backed scouting."""

from datetime import timedelta
from os import getenv
from operator import eq, ge, le

from sqlalchemy import extract, func, select, true

from scoutiq_db.models import (
    Club, Competition, DatasetImport, DatasetProvider, ExternalPlayerIdentity,
    MarketValuation, Player, PlayerSeasonStats, Season,
)
from scoutiq_ingest.preprocess import per_90

from .schemas import EligibleValuation, Performance, PlayerSummary


def summarize(player):
    return PlayerSummary(id=player.id, display_name=player.display_name,
                         birth_year=player.birth_year, nationality=player.nationality)


def performance_query():
    stats = PlayerSeasonStats
    latest = (
        select(
            stats.id.label("profile_id"),
            func.row_number().over(
                partition_by=(stats.player_id, stats.club_id, stats.season_id, stats.provider_id),
                order_by=(DatasetImport.imported_at.desc(), DatasetImport.id.desc()),
            ).label("version"),
        )
        .join(DatasetImport, stats.import_id == DatasetImport.id)
        .subquery()
    )
    return (
        select(stats, Player, Club, Competition, Season, DatasetProvider, DatasetImport)
        .join(latest, latest.c.profile_id == stats.id)
        .join(Player, stats.player_id == Player.id)
        .join(Club, stats.club_id == Club.id)
        .join(Season, stats.season_id == Season.id)
        .join(Competition, Season.competition_id == Competition.id)
        .join(DatasetProvider, stats.provider_id == DatasetProvider.id)
        .join(DatasetImport, stats.import_id == DatasetImport.id)
        .where(latest.c.version == 1)
    )


def serialize_performance(row):
    stats, player, club, competition, season, provider, batch, *valuation = row
    return Performance(
        profile_id=stats.id, player=summarize(player), club_id=club.id, club=club.name,
        competition_id=competition.id, competition=competition.name, season_id=season.id,
        season=season.label, provider=provider.code, release=batch.release,
        approximate_age=season.ends_on.year - player.birth_year if player.birth_year is not None else None,
        position=stats.position, minutes=stats.minutes, goals=stats.goals,
        assists=stats.assists, expected_goals=stats.expected_goals,
        goals_per90=per_90(stats.goals, stats.minutes),
        assists_per90=per_90(stats.assists, stats.minutes),
        expected_goals_per90=per_90(stats.expected_goals, stats.minutes),
        eligible_valuation=EligibleValuation(amount_eur=valuation[0], observed_on=valuation[1])
        if valuation and valuation[0] is not None else None,
    )


def valuation_query():
    return (
        select(MarketValuation, DatasetProvider, DatasetImport)
        .join(ExternalPlayerIdentity, MarketValuation.identity_id == ExternalPlayerIdentity.id)
        .join(DatasetProvider, MarketValuation.provider_id == DatasetProvider.id)
        .join(DatasetImport, MarketValuation.import_id == DatasetImport.id)
    )


def valuation_provider_code(session):
    statement = select(DatasetProvider.code).where(
        select(MarketValuation.id).where(MarketValuation.provider_id == DatasetProvider.id).exists()
    )
    configured = getenv("SCOUTIQ_VALUATION_PROVIDER")
    if configured:
        statement = statement.where(DatasetProvider.code == configured)
    providers = session.scalars(statement.limit(2)).all()
    return providers[0] if len(providers) == 1 else None


def eligible_observation(provider, cutoff):
    return (
        select(MarketValuation.amount_eur, MarketValuation.observed_on)
        .join(ExternalPlayerIdentity, MarketValuation.identity_id == ExternalPlayerIdentity.id)
        .join(DatasetProvider, MarketValuation.provider_id == DatasetProvider.id)
        .where(ExternalPlayerIdentity.player_id == Player.id,
               DatasetProvider.code == provider,
               MarketValuation.observed_on.between(cutoff - timedelta(days=180), cutoff))
        .order_by(MarketValuation.observed_on.desc(), MarketValuation.id.desc())
        .limit(1).correlate(Player).lateral("eligible_valuation")
    )


def filtered_performances(filters):
    stats = PlayerSeasonStats
    statement = performance_query()
    if filters.q:
        statement = statement.where(func.lower(Player.display_name.collate("pg_unicode_fast")).contains(filters.q.lower(), autoescape=True))
    if filters.nationality:
        statement = statement.where(func.lower(Player.nationality) == filters.nationality.lower())
    historical_age = extract("year", Season.ends_on) - Player.birth_year
    conditions = (
        (filters.club_id, stats.club_id, eq),
        (filters.competition_id, Season.competition_id, eq),
        (filters.season_id, stats.season_id, eq),
        (filters.position, stats.position, eq),
        (filters.min_minutes, stats.minutes, ge),
        (filters.min_birth_year, Player.birth_year, ge),
        (filters.max_birth_year, Player.birth_year, le),
        (filters.min_age, historical_age, ge),
        (filters.max_age, historical_age, le),
    )
    for value, column, operation in conditions:
        if value is not None:
            statement = statement.where(operation(column, value))
    ordering = {
        "name": func.lower(Player.display_name.collate("pg_unicode_fast")),
        "minutes": stats.minutes.desc(),
        "goals": stats.goals.desc().nulls_last(),
        "age": historical_age.asc().nulls_last(),
    }
    if filters.valuation_as_of is not None:
        observation = eligible_observation(filters.valuation_provider, filters.valuation_as_of)
        amount = observation.c.amount_eur
        statement = statement.join(observation, true()).add_columns(amount, observation.c.observed_on)
        if filters.min_value_eur is not None:
            statement = statement.where(amount >= filters.min_value_eur)
        if filters.max_value_eur is not None:
            statement = statement.where(amount <= filters.max_value_eur)
        ordering.update(value_asc=amount.asc(), value_desc=amount.desc())
    return statement, (ordering[filters.sort], stats.id)



import os
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from scoutiq_db.config import database_engine, database_url
from scoutiq_db.models import (
    Base, ClubMembership, DatasetImport, DatasetProvider, ExternalPlayerIdentity,
    MarketValuation, Player, PlayerSeasonStats, Shortlist, ShortlistEntry,
)
from scoutiq_db.queries import valuation_as_of
from scoutiq_db.seed import seed


@pytest.fixture
def migrated_db():
    variable = "SCOUTIQ_TEST_DATABASE_URL"
    if not os.environ.get(variable):
        pytest.skip(f"{variable} is required for PostgreSQL integration tests")
    if database_url(variable).database != "scoutiq_test":
        pytest.fail("Use the dedicated scoutiq_test database.")
    engine = database_engine(variable)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    schema = f"test_{uuid4().hex}"
    try:
        with engine.connect() as connection:
            with connection.begin() as transaction:
                connection.execute(text(f'CREATE SCHEMA "{schema}"'))
                connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
                yield connection, config, schema
                transaction.rollback()
    finally:
        engine.dispose()


def counts(connection):
    return {
        table.name: connection.scalar(select(func.count()).select_from(table))
        for table in Base.metadata.sorted_tables
    }


def test_migration_upgrade_and_downgrade(migrated_db):
    connection, config, schema = migrated_db
    tables = set(inspect(connection).get_table_names(schema=schema))
    assert set(Base.metadata.tables) <= tables
    command.downgrade(config, "base")
    assert set(inspect(connection).get_table_names(schema=schema)) == {"alembic_version"}
    command.upgrade(config, "head")
    assert set(Base.metadata.tables) <= set(inspect(connection).get_table_names(schema=schema))


def test_seed_can_be_replayed_without_duplicates(migrated_db):
    connection, _, _ = migrated_db
    assert seed(connection)
    before = counts(connection)
    assert not seed(connection)
    assert counts(connection) == before
    assert before["players"] == 6
    assert before["player_season_stats"] == 7
    assert before["dataset_providers"] == before["dataset_imports"] == 2
    assert before["market_valuations"] == 3


def test_identity_club_stints_and_nullable_metrics(migrated_db):
    connection, _, _ = migrated_db
    seed(connection)
    with Session(bind=connection) as session:
        player = session.scalars(select(Player).filter_by(display_name="Ana Ficción")).one()
        stints = session.scalars(select(PlayerSeasonStats).filter_by(player_id=player.id)).all()
        assert len(stints) == 2
        assert len({stint.club_id for stint in stints}) == 2
        assert len({stint.season_id for stint in stints}) == 1
        assert {stint.minutes for stint in stints} == {450, 1800}
        assert [stint.goals for stint in stints] == [0, 0]
        assert {stint.assists for stint in stints} == {4, None}
        assert {str(stint.expected_goals) for stint in stints} == {"0.000", "1.500"}
        assert len(session.scalars(select(ClubMembership).filter_by(player_id=player.id)).all()) == 2
        assert len(session.scalars(select(ExternalPlayerIdentity).filter_by(player_id=player.id)).all()) == 2
        unmatched = session.scalars(select(Player).filter_by(display_name="Cora Unknown")).one()
        assert session.scalars(select(PlayerSeasonStats).filter_by(player_id=unmatched.id)).one().goals is None
        assert valuation_as_of(session, unmatched.id, "synthetic-values", date(2025, 5, 30)) is None


def test_valuation_lookup_keeps_history_and_excludes_future_rows(migrated_db):
    connection, _, _ = migrated_db
    seed(connection)
    with Session(bind=connection) as session:
        player_id = session.scalar(select(Player.id).filter_by(display_name="Ana Ficción"))
        assert valuation_as_of(session, player_id, "synthetic-values", date(2025, 5, 29)) is None
        historical = valuation_as_of(session, player_id, "synthetic-values", date(2025, 5, 30))
        later = valuation_as_of(session, player_id, "synthetic-values", date(2025, 6, 3))
        assert (historical.observed_on, historical.amount_eur) == (date(2025, 5, 30), 17_000_000)
        assert later.amount_eur == 20_000_000


def test_database_rejects_duplicate_shortlist_entries_and_wrong_provider(migrated_db):
    connection, _, _ = migrated_db
    seed(connection)
    with Session(bind=connection) as session:
        player_id = session.scalar(select(Player.id))
        shortlist = Shortlist(name="Synthetic shortlist")
        session.add(shortlist)
        session.flush()
        shortlist_id = shortlist.id
        session.add(ShortlistEntry(shortlist_id=shortlist_id, player_id=player_id))
        session.flush()
        with pytest.raises(IntegrityError), session.begin_nested():
            session.add(ShortlistEntry(shortlist_id=shortlist_id, player_id=player_id))
            session.flush()

        observation = session.scalar(select(MarketValuation))
        stats_source = session.scalar(select(DatasetProvider.id).filter_by(code="synthetic-stats"))
        stats_import = session.scalar(select(DatasetImport.id).filter_by(provider_id=stats_source))
        with pytest.raises(IntegrityError), session.begin_nested():
            session.add(MarketValuation(provider_id=stats_source, import_id=stats_import,
                                       identity_id=observation.identity_id,
                                       observed_on=date(2026, 1, 1), amount_eur=1000))
            session.flush()


def test_failed_seed_rolls_back_entire_batch(migrated_db, monkeypatch):
    from scoutiq_db import seed as seed_module

    connection, _, _ = migrated_db
    original = seed_module.ensure

    def fail_on_valuation(session, model, key, **fields):
        if model is MarketValuation:
            raise RuntimeError("simulated failure")
        return original(session, model, key, **fields)

    with monkeypatch.context() as patch:
        patch.setattr(seed_module, "ensure", fail_on_valuation)
        with pytest.raises(RuntimeError, match="simulated failure"), connection.begin_nested():
            seed(connection)
    assert not any(counts(connection).values())
    assert seed(connection)


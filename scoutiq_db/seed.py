"""Seed the migrated database with fictional Phase 1A inputs."""

import hashlib
import io
import json
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from scoutiq_ingest import synthetic
from scoutiq_ingest.matching import normalize, rapidfuzz_score
from scoutiq_ingest.pipeline import read_rows
from scoutiq_ingest.preprocess import prepare

from .config import database_engine
from .models import (
    Club, ClubMembership, Competition, DatasetImport, DatasetProvider,
    ExternalPlayerIdentity, MarketValuation, Player, PlayerSeasonStats, Season,
)

@dataclass(frozen=True)
class ImportSource:
    statistics: str
    valuations: str
    competition_code: str
    competition_name: str
    release: str


SYNTHETIC = ImportSource(
    "synthetic-stats", "synthetic-values", "SYN-PL", "Fictional League", "phase1b-synthetic-v2",
)
REAL_STATISTICS_PROVIDER = "fbref-kaggle"


def performance_stint_id(name, birth_year, club):
    row_key = (normalize(name), birth_year, normalize(club))
    return "stint/" + hashlib.sha256(json.dumps(row_key).encode()).hexdigest()


def ensure(session, model, key, **fields):
    """Insert a new natural key or return its existing internal ID."""
    table = model.__table__
    statement = insert(table).values(**key, **fields).on_conflict_do_nothing(
        index_elements=list(key)
    ).returning(table.c.id)
    inserted_id = session.scalar(statement)
    if inserted_id is not None:
        return inserted_id
    return session.execute(select(model.id).filter_by(**key)).scalar_one()


def fixture_tables():
    return {
        name: read_rows(io.StringIO(getattr(synthetic, name.upper())))
        for name in ("stats", "players", "clubs", "games", "appearances", "valuations")
    }


def seed(connection):
    """Import in the caller's transaction. Return whether a batch was written."""
    tables, profiles, _, _ = prepare(fixture_tables(), rapidfuzz_score)
    return write_batch(connection, tables, profiles, SYNTHETIC)


def write_batch(connection, tables, profiles, source: ImportSource):
    """Persist an already validated batch in the caller's transaction."""
    if any(row["minutes"] is None for row in profiles):
        raise ValueError("This schema requires measured minutes for persisted club-season statistics.")
    # Preserve the original fixture fingerprint across the Phase 2A refactor.
    batch_content = tables if source == SYNTHETIC else (tables, profiles)
    fingerprint = hashlib.sha256(
        json.dumps(batch_content, sort_keys=True, default=str).encode()
    ).hexdigest()
    with Session(bind=connection) as session:
        # Serialize the dataset-family check with both writers, including on an empty database.
        if source.statistics in {SYNTHETIC.statistics, REAL_STATISTICS_PROVIDER}:
            session.execute(text("LOCK TABLE dataset_providers IN SHARE ROW EXCLUSIVE MODE"))
            other = REAL_STATISTICS_PROVIDER if source.statistics == SYNTHETIC.statistics else SYNTHETIC.statistics
            if session.scalar(select(DatasetProvider.id).where(DatasetProvider.code == other)) is not None:
                raise ValueError("Use separate PostgreSQL databases for real and synthetic ScoutIQ imports.")
        stats_source = ensure(session, DatasetProvider, {"code": source.statistics},
                              name=source.statistics)
        # Serialize replays of this source before checking the batch key.
        session.execute(select(DatasetProvider.id).where(
            DatasetProvider.id == stats_source
        ).with_for_update())
        batch_key = {"provider_id": stats_source, "release": source.release, "fingerprint": fingerprint}
        if session.scalar(select(DatasetImport.id).filter_by(**batch_key)) is not None:
            return False

        value_source = ensure(session, DatasetProvider, {"code": source.valuations},
                              name=source.valuations)
        stats_batch = ensure(session, DatasetImport, batch_key)
        value_batch = ensure(session, DatasetImport, {**batch_key, "provider_id": value_source})
        competition = ensure(session, Competition, {"code": source.competition_code}, name=source.competition_name)
        start, end = date(2024, 8, 16), date(2025, 5, 25)
        if source.statistics == REAL_STATISTICS_PROVIDER:
            dates = [date.fromisoformat(game["date"]) for game in tables["games"]]
            start, end = min(dates), max(dates)
        season = ensure(session, Season, {"competition_id": competition, "label": "2024-25"},
                        starts_on=start, ends_on=end)
        clubs = {
            row["club_id"]: ensure(session, Club, {"code": f"{source.competition_code}/{normalize(row['name'])}"},
                                   name=row["name"])
            for row in tables["clubs"]
        }
        club_names = {row["name"]: clubs[row["club_id"]] for row in tables["clubs"]}

        linked = {}
        for row in profiles:
            match_id = row["transfermarkt_id"]

            if source == SYNTHETIC:
                external_id = match_id or f'fixture/{row["Player"]}/{row["Born"] or "unknown"}'
            else:
                # No stable performance player ID is documented for the selected file.
                external_id = performance_stint_id(row["Player"], row["birth_year"], row["Squad"])
            identity_key = {"provider_id": stats_source, "external_id": external_id}
            player_id = session.scalar(select(ExternalPlayerIdentity.player_id).filter_by(
                **identity_key
            ))
            match_owner = session.scalar(select(ExternalPlayerIdentity.player_id).filter_by(
                provider_id=value_source, external_id=match_id,
            )) if match_id else None
            if player_id is not None and match_owner is not None and player_id != match_owner:
                raise ValueError("The reviewed match would merge existing players. Reconcile their IDs first.")
            if player_id is None and match_owner is not None:
                player_id = match_owner
                ensure(session, ExternalPlayerIdentity, identity_key, player_id=player_id)
            if player_id is None:
                player = Player(display_name=row["Player"], birth_year=row["birth_year"],
                                nationality=row["nationality"])
                session.add(player)
                session.flush()
                player_id = player.id
                ensure(session, ExternalPlayerIdentity, identity_key, player_id=player_id)

            if match_id:
                identity = ensure(session, ExternalPlayerIdentity, {
                    "provider_id": value_source, "external_id": match_id,
                }, player_id=player_id)
                linked[match_id] = (player_id, identity)
            if row["Squad"] not in club_names:
                club_names[row["Squad"]] = ensure(session, Club, {
                    "code": f'{source.competition_code}/{normalize(row["Squad"])}',
                }, name=row["Squad"])
            ensure(session, PlayerSeasonStats, {
                "import_id": stats_batch, "player_id": player_id,
                "club_id": club_names[row["Squad"]], "season_id": season,
            }, provider_id=stats_source, position=row["position_group"] or "unknown",
                minutes=row["minutes"], goals=row["goals"], assists=row["assists"],
                expected_goals=row["expected_goals"])

        game_dates = {row["game_id"]: date.fromisoformat(row["date"]) for row in tables["games"]}
        for row in tables["appearances"]:
            match = linked.get(row["player_id"])
            if match:
                observed_on = game_dates[row["game_id"]]
                ensure(session, ClubMembership, {
                    "provider_id": value_source, "player_id": match[0],
                    "club_id": clubs[row["player_club_id"]], "starts_on": observed_on,
                }, import_id=value_batch, ends_on=observed_on)
        for row in tables["valuations"]:
            match = linked.get(row["player_id"])
            if match:
                key = {"identity_id": match[1], "observed_on": date.fromisoformat(row["date"])}
                amount = int(row["market_value_in_eur"])
                valuation_id = ensure(session, MarketValuation, key, provider_id=value_source,
                                      import_id=value_batch, amount_eur=amount)
                if session.get(MarketValuation, valuation_id).amount_eur != amount:
                    raise ValueError("Conflicting valuation on an existing observation date.")
        # The bound Session releases its work to the caller's still-active transaction.
        session.commit()
        return True


def main():
    engine = database_engine()
    try:
        with engine.begin() as connection:
            inserted = seed(connection)
        print("Synthetic batch imported." if inserted else "Synthetic batch already imported.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()




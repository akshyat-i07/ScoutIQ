"""Safely enrich existing local FBref imports without replacing any profile."""

import argparse
import csv
import re
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from scoutiq_db.config import database_engine, database_url
from scoutiq_db.models import Club, Competition, DatasetImport, DatasetProvider, ExternalPlayerIdentity, PlayerSeasonStats, Season
from scoutiq_db.seed import REAL_STATISTICS_PROVIDER, performance_stint_id

from .csv_source import LEAGUES, load_mappings
from .matching import normalize
from .metrics import SOURCE_COLUMNS
from .preprocess import POSITIONS, decimal_value, text_value

EXPOSURE_COLUMNS = {"Won", "Lost_stats_misc", "SoTA"}


def position_observations(row):
    observations = {}
    for column in SOURCE_COLUMNS | EXPOSURE_COLUMNS:
        raw = text_value(row.get(column))
        if not raw:
            continue
        if column == "PSxG+/-":
            value = Decimal(raw)
            if not value.is_finite():
                raise ValueError("Invalid post-shot expected goals differential.")
        else:
            value = decimal_value(raw, column)
        observations[column] = float(value)
    return observations


def enrich_profiles(connection, performance, club_catalogue, mappings_dir, release, competition_ids, *, encoding="utf-8-sig"):
    with Session(bind=connection) as session:
        statement = (
            select(PlayerSeasonStats, Competition.code, Club.name)
            .join(Club, Club.id == PlayerSeasonStats.club_id)
            .join(Season, Season.id == PlayerSeasonStats.season_id)
            .join(Competition, Competition.id == Season.competition_id)
            .join(DatasetImport, DatasetImport.id == PlayerSeasonStats.import_id)
            .join(DatasetProvider, DatasetProvider.id == PlayerSeasonStats.provider_id)
            .where(DatasetImport.release == release, DatasetProvider.code == REAL_STATISTICS_PROVIDER,
                   Season.label == "2024-25", Competition.code.in_(competition_ids))
            .with_for_update(of=PlayerSeasonStats)
        )
        existing = {}
        for profile, competition, club in session.execute(statement):
            key = (competition, normalize(club), profile.player_id)
            if key in existing:
                raise ValueError("The pinned release contains multiple versions for the same stint.")
            existing[key] = profile
        if not existing:
            raise ValueError("No existing profiles match the requested release and leagues.")
        identities = dict(session.execute(
            select(ExternalPlayerIdentity.external_id, ExternalPlayerIdentity.player_id)
            .join(DatasetProvider, DatasetProvider.id == ExternalPlayerIdentity.provider_id)
            .where(DatasetProvider.code == REAL_STATISTICS_PROVIDER)
        ).all())
        # Reuse the same alias files and canonical club names as the original importer.
        club_names = {}
        for code in competition_ids:
            aliases, _, _ = load_mappings(mappings_dir / f"{code}-mappings.json")
            for name, club_id in aliases.items():
                club_names[(code, normalize(name))] = club_id
        code_by_name = {normalize(LEAGUES[code][0]): code for code in competition_ids}
        code_by_name.update({normalize(LEAGUES[code][1]): code for code in competition_ids})
        # Transfermarkt club IDs are not stored on the club model. Resolve aliases
        # against the local catalogue and require the resulting key to match.
        with club_catalogue.open(encoding=encoding, newline="") as clubs:
            canonical = {row["club_id"]: normalize(row["name"]) for row in csv.DictReader(clubs)}
        seen = {}
        with performance.open(encoding=encoding, newline="") as source:
            reader = csv.DictReader(source)
            required = SOURCE_COLUMNS | {"Player", "Born", "Comp", "Squad", "Pos", "Min", "Gls", "Ast", "xG"}
            if missing := required - set(reader.fieldnames or []):
                raise ValueError(f"Missing observations: {', '.join(sorted(missing))}")
            for row in reader:
                competition = code_by_name.get(normalize(row["Comp"]))
                club = normalize(row["Squad"])
                if not competition or re.fullmatch(r"\d+ (?:squads?|clubs?|teams?)", club):
                    continue
                alias = club_names.get((competition, club))
                if alias is not None:
                    club = canonical[alias]
                birth_year = decimal_value(row["Born"], "Born", integer=True)
                external = performance_stint_id(row["Player"], birth_year, club)
                profile = existing.get((competition, club, identities.get(external)))
                if profile is None:
                    raise ValueError(f"No existing profile matches CSV line {reader.line_num}.")
                base = [decimal_value(row[column], column) for column in ("Min", "Gls", "Ast", "xG")]
                if base != [profile.minutes, profile.goals, profile.assists, profile.expected_goals]:
                    raise ValueError(f"Existing observations disagree with CSV line {reader.line_num}.")
                observations = position_observations(row)
                recorded = list(dict.fromkeys(POSITIONS[code] for value in row["Pos"].split(",")
                                              if (code := value.strip().upper()) in POSITIONS))
                if (recorded[0] if recorded else "unknown") != profile.position:
                    raise ValueError(f"Recorded position disagrees with CSV line {reader.line_num}.")
                if recorded:
                    observations["_recorded_positions"] = recorded
                if profile.id in seen and seen[profile.id] != observations:
                    raise ValueError(f"Conflicting observations for CSV line {reader.line_num}.")
                if profile.metric_observations is not None and any(
                    observations.get(key) != value for key, value in profile.metric_observations.items()
                ):
                    raise ValueError(f"Existing enriched observations disagree with CSV line {reader.line_num}.")
                seen[profile.id] = observations
        if len(seen) != len(existing):
            raise ValueError("The CSV did not reconcile every existing profile in scope.")
        changed = 0
        for profile in existing.values():
            if profile.metric_observations != seen[profile.id]:
                profile.metric_observations = seen[profile.id]
                changed += 1
        session.commit()
        return len(seen), changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--performance", required=True, type=Path)
    parser.add_argument("--clubs", type=Path, default=Path("data/raw/transfermarket/clubs.csv"))
    parser.add_argument("--mappings-dir", required=True, type=Path)
    parser.add_argument("--release", required=True)
    parser.add_argument("--league", choices=LEAGUES, action="append")
    parser.add_argument("--authorize-local-processing", action="store_true")
    args = parser.parse_args()
    if not args.authorize_local_processing:
        parser.error("Operator authorization for private local processing is required.")
    variable = "SCOUTIQ_REAL_DATABASE_URL"
    url = database_url(variable)
    if url.host not in {"localhost", "127.0.0.1", "::1"} or url.database != "scoutiq_real" or url.query:
        parser.error(f"{variable} must target the dedicated loopback scoutiq_real database.")
    print("Operator authorized local processing. Third-party licensing permission remains unconfirmed.")
    engine = database_engine(variable)
    try:
        with engine.begin() as connection:
            reconciled, changed = enrich_profiles(connection, args.performance, args.clubs, args.mappings_dir, args.release,
                                                   args.league or list(LEAGUES))
        print(f"Reconciled {reconciled} existing profiles; updated {changed}.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

"""Run configurable CSV ingestion with operator authorization for private local processing."""

import argparse
import csv
from collections import Counter
from pathlib import Path

from sqlalchemy.exc import ArgumentError

from scoutiq_db.config import database_engine, database_url
from scoutiq_db.seed import REAL_STATISTICS_PROVIDER, ImportSource, write_batch

from .csv_source import LEAGUES, SourceFiles, prepare_csv_batch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--performance", type=Path, required=True)
    parser.add_argument("--transfermarkt-dir", type=Path, required=True)
    parser.add_argument("--release", required=True, help="Pinned label for the pair of exports.")
    parser.add_argument("--league", choices=LEAGUES, default="GB1")
    parser.add_argument("--mappings", type=Path, help="Local JSON for reviewed links and source aliases.")
    parser.add_argument("--encoding", default="utf-8-sig")
    parser.add_argument("--authorize-local-processing", action="store_true")
    parser.add_argument("--write-db", action="store_true", help="Apply the batch to the configured database.")
    args = parser.parse_args()
    if not args.authorize_local_processing:
        parser.error("Operator authorization for private local processing is required.")
    print("Operator authorized local processing. Third-party licensing permission remains unconfirmed.")
    if not args.release.strip() or len(args.release) > 100:
        parser.error("Release must contain 1–100 characters.")
    target = "SCOUTIQ_REAL_DATABASE_URL"
    if args.write_db:
        try:
            url = database_url(target)
        except (ArgumentError, RuntimeError, ValueError):
            parser.error(f"Set {target} to the dedicated local PostgreSQL database.")
        if (url.host not in {"127.0.0.1", "localhost", "::1"} or url.query
                or not url.database or url.database in {"scoutiq", "scoutiq_test"}):
            parser.error(f"{target} must point to a separate loopback PostgreSQL database.")
    files = SourceFiles(args.performance, args.transfermarkt_dir, args.mappings, args.encoding)
    tables, profiles, review, duplicates = prepare_csv_batch(
        files, local_processing_authorized=args.authorize_local_processing, competition_id=args.league
    )
    source = ImportSource(REAL_STATISTICS_PROVIDER, "transfermarkt-kaggle", args.league, LEAGUES[args.league][1], args.release)
    output = Path("data/review")
    output.mkdir(parents=True, exist_ok=True)
    fields = ("player", "club", "birth_year", "candidate_id", "candidate_name",
              "candidate_birth_year", "candidate_citizenship", "name_similarity")
    review_name = "premier-league-2024-25.csv" if args.league == "GB1" else f"{args.league}-2024-25.csv"
    with (output / review_name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(review)
    print(f"Profiles: {len(profiles)}. Duplicate rows removed: {duplicates}.")
    print(f"Identity by profile: {dict(Counter(row['identity_status'] for row in profiles))}.")
    print(f"Valuations by profile: {dict(Counter(row['valuation_status'] for row in profiles))}.")
    linked = [row for row in profiles if row["transfermarkt_id"] is not None]
    print(f"Linked profiles: {len(linked)}/{len(profiles)} ({len(linked) / len(profiles):.1%}).")
    print(f"Distinct linked source identities: {len({row['transfermarkt_id'] for row in linked})}.")
    if args.write_db:
        engine = database_engine(target)
        try:
            with engine.begin() as connection:
                inserted = write_batch(connection, tables, profiles, source)
            print("Batch imported." if inserted else "Batch already imported.")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()


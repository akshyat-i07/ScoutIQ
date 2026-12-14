"""Audit local CSV exports with operator authorization for private local processing."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import date
from pathlib import Path

from .audit import value_type
from .preprocess import REQUIRED_FIELDS, text_value

FILES = {
    "players.csv": ("player_id",),
    "clubs.csv": ("club_id",),
    "games.csv": ("game_id",),
    "appearances.csv": ("appearance_id",),
    "player_valuations.csv": ("player_id", "date"),
    "transfers.csv": ("player_id", "transfer_date", "from_club_id", "to_club_id"),
}
BREAKDOWNS = ("Comp", "Squad", "Pos", "position", "sub_position", "competition_id", "season")


def audit_file(path, key, *, encoding):
    columns = {}
    groups = {}
    seen_rows, seen_keys = set(), set()
    duplicates = repeated_keys = missing_keys = malformed = rows = 0
    daterange = None
    with path.open(encoding=encoding, newline="") as stream:
        reader = csv.reader(stream, strict=True)
        headers = next(reader, [])
        if not headers or len(headers) != len(set(headers)):
            raise ValueError(f"Empty or duplicate CSV header in {path.name}.")
        columns = {name: Counter() for name in headers}
        groups = {name: Counter() for name in BREAKDOWNS if name in columns}
        key_indices = [headers.index(name) for name in key] if set(key) <= columns.keys() else []
        date_index = headers.index("date") if path.name == "player_valuations.csv" and "date" in columns else None
        invalid_dates = 0
        for raw in reader:
            rows += 1
            if len(raw) != len(headers):
                malformed += 1
                continue
            digest = hashlib.blake2b(repr(raw).encode(), digest_size=16).digest()
            duplicates += digest in seen_rows
            seen_rows.add(digest)
            if key_indices:
                natural = tuple(text_value(raw[i]) for i in key_indices)
                if not all(natural):
                    missing_keys += 1
                else:
                    digest = hashlib.blake2b(repr(natural).encode(), digest_size=16).digest()
                    repeated_keys += digest in seen_keys
                    seen_keys.add(digest)
            for name, raw_value in zip(headers, raw):
                value = text_value(raw_value)
                columns[name][value_type(value)] += 1
                if name in groups and value:
                    groups[name][value] += 1
            if date_index is not None:
                raw_date = text_value(raw[date_index])
                if raw_date:
                    try:
                        observed_on = date.fromisoformat(raw_date)
                    except ValueError:
                        invalid_dates += 1
                    else:
                        daterange = (min(daterange[0], observed_on), max(daterange[1], observed_on)) if daterange else (observed_on, observed_on)
    valid = rows - malformed
    return {
        "rows": rows, "column_count": len(columns), "malformed_rows": malformed,
        "columns": {name: {"types": kinds, "missing": kinds["missing"],
                           "missing_percent": round(100 * kinds["missing"] / valid, 4) if valid else None}
                    for name, kinds in columns.items()},
        "duplicate_rows": duplicates, "key": key if key_indices else None,
        "duplicate_keys": repeated_keys if key_indices else None,
        "missing_keys": missing_keys if key_indices else None,
        "breakdowns": groups, "valuation_date_range": daterange,
        "invalid_valuation_dates": invalid_dates if date_index is not None else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--performance", type=Path, required=True)
    parser.add_argument("--transfermarkt-dir", type=Path, required=True)
    parser.add_argument("--encoding", default="utf-8-sig")
    parser.add_argument("--authorize-local-processing", action="store_true")
    args = parser.parse_args()
    if not args.authorize_local_processing:
        parser.error("Operator authorization for local analysis and report retention is required.")
    print("Operator authorized local processing. Third-party licensing permission remains unconfirmed.")
    inputs = [("stats", args.performance, ("Player", "Born", "Squad", "Comp"))]
    inputs.extend(("valuations" if name == "player_valuations.csv" else Path(name).stem,
                   args.transfermarkt_dir / name, key) for name, key in FILES.items())
    audit = {}
    for table, path, key in inputs:
        report = audit_file(path, key, encoding=args.encoding)
        report["missing_adapter_columns"] = sorted(REQUIRED_FIELDS.get(table, set()) - report["columns"].keys())
        audit[table] = report
    output = Path(__file__).resolve().parents[1] / "data/review/phase2c-audit.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as stream:
        json.dump(audit, stream, ensure_ascii=False, indent=2, default=str)
    print(f"Audit written to {output}.")


if __name__ == "__main__":
    main()

"""Run a synthetic-only integration and emit clearly labelled files."""

import argparse
import csv
import io
import json
from difflib import SequenceMatcher
from pathlib import Path

from . import synthetic
from .audit import describe
from .matching import rapidfuzz_score
from .pipeline import read_rows
from .preprocess import prepare


def demo_score(left, right):
    return 100 * SequenceMatcher(None, left, right).ratio()


def write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo-scorer", action="store_true", help="Use the synthetic-only offline scorer.")
    args = parser.parse_args()
    tables = {
        name: read_rows(io.StringIO(getattr(synthetic, name.upper())))
        for name in ("stats", "players", "clubs", "games", "appearances", "valuations")
    }
    scorer = demo_score if args.demo_scorer else rapidfuzz_score
    try:
        _, profiles, review, duplicates_removed = prepare(tables, scorer)
    except ModuleNotFoundError as error:
        if error.name != "rapidfuzz":
            raise
        parser.error("Install requirements.txt or use --demo-scorer for synthetic fixtures.")
    output = Path(".phase1a")
    output.mkdir(exist_ok=True)
    keys = {
        "stats": ("Player", "Born", "Squad", "Comp"), "players": ("player_id",),
        "clubs": ("club_id",), "games": ("game_id",),
        "appearances": ("player_id", "game_id"), "valuations": ("player_id", "date"),
    }
    audit = {name: describe(rows, keys[name]) for name, rows in tables.items()}
    audit["normalized_duplicates_removed"] = duplicates_removed
    (output / "synthetic_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    write_rows(output / "synthetic_integrated.csv", profiles)
    write_rows(output / "synthetic_manual_review.csv", review)
    print(f"Synthetic only: {len(profiles)} profiles, {len(review)} review suggestions.")


if __name__ == "__main__":
    main()



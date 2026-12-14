"""Read the documented CSV exports with operator authorization for private local processing."""

import csv
import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .matching import normalize, rapidfuzz_score
from .preprocess import OPTIONAL_FIELDS, REQUIRED_FIELDS, prepare, text_value

LEAGUES = {
    "GB1": ("eng Premier League", "Premier League"),
    "ES1": ("es La Liga", "La Liga"),
    "L1": ("de Bundesliga", "Bundesliga"),
    "IT1": ("it Serie A", "Serie A"),
    "FR1": ("fr Ligue 1", "Ligue 1"),
}


@dataclass(frozen=True)
class SourceFiles:
    performance: Path
    transfermarkt: Path
    mappings: Path | None = None
    encoding: str = "utf-8-sig"


def read_selected(path, table, keep, encoding):
    required = REQUIRED_FIELDS[table]
    selected_columns = required | OPTIONAL_FIELDS.get(table, set())
    with path.open(encoding=encoding, newline="") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames or []
        if len(columns) != len(set(columns)) or not required <= set(columns):
            raise ValueError(f"Invalid {path.name} header. Expected: {', '.join(sorted(required))}.")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Malformed record in {path.name} near line {reader.line_num}.")
            trimmed = {column: text_value(value) for column, value in row.items()
                       if column in selected_columns}
            if keep(trimmed):
                yield trimmed


def load_mappings(path):
    if path is None:
        return {}, {}, {}
    with path.open(encoding="utf-8-sig") as stream:
        overrides = json.load(stream)
    club_aliases = {key: str(value) for key, value in overrides.get("club_aliases", {}).items()}
    nations = {normalize(key): normalize(value)
               for key, value in overrides.get("nation_aliases", {}).items()}
    reviewed = {}
    for row in overrides.get("reviewed", []):
        key = (normalize(row["player"]), str(row.get("birth_year") or ""), str(row["club_id"]))
        if key in reviewed:
            raise ValueError("Duplicate reviewed identity key.")
        reviewed[key] = str(row["transfermarkt_id"])
    return club_aliases, nations, reviewed


def read_league(files, *, local_processing_authorized, competition_id):
    if not local_processing_authorized:
        raise PermissionError("Operator authorization for private local CSV processing is required.")

    def table(name, keep):
        filename = "player_valuations.csv" if name == "valuations" else f"{name}.csv"
        path = files.performance if name == "stats" else files.transfermarkt / filename
        return list(read_selected(path, name, keep, files.encoding))

    def league_game(row):
        return (row["competition_id"] == competition_id and row["season"] == "2024"
                and date(2024, 8, 1) <= date.fromisoformat(row["date"]) <= date(2025, 5, 30))

    source_name, league_name = LEAGUES[competition_id]
    def league_stats(row):
        return (
            normalize(row["Comp"]) in {normalize(league_name), normalize(source_name)}
            and not re.fullmatch(r"\d+ (?:squads?|clubs?|teams?)", normalize(row["Squad"]))
        )

    games = table("games", league_game)
    game_ids = {row["game_id"] for row in games}
    appearances = table("appearances", lambda row: row["game_id"] in game_ids
                        and row["competition_id"] == competition_id)
    player_ids = {row["player_id"] for row in appearances}
    club_ids = {row["player_club_id"] for row in appearances}
    stats = table("stats", league_stats)
    if not stats or not games or not appearances:
        raise ValueError(f"The selected inputs have no usable 2024–25 {league_name} slice.")
    return {
        "stats": stats, "games": games, "appearances": appearances,
        "clubs": table("clubs", lambda row: row["club_id"] in club_ids),
        "players": table("players", lambda row: row["player_id"] in player_ids),
        "valuations": table("valuations", lambda row: row["player_id"] in player_ids),
    }


def prepare_csv_batch(files, *, local_processing_authorized, competition_id="GB1"):
    tables = read_league(files, local_processing_authorized=local_processing_authorized, competition_id=competition_id)
    clubs, nations, reviewed = load_mappings(files.mappings)
    return prepare(tables, rapidfuzz_score, club_aliases=clubs, nation_aliases=nations, reviewed=reviewed,
                   competition_id=competition_id, stats_competition=LEAGUES[competition_id][0])

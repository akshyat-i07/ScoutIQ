"""Normalize and validate approved FBref/Transfermarkt-shaped inputs."""

from collections import Counter
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .matching import normalize
from .pipeline import integrate

MISSING = {"", "-", "—", "na", "n/a", "nan", "null"}
METRICS = {
    "Gls": "goals", "Ast": "assists", "xG": "expected_goals", "Sh": "shots",
    "KP": "key_passes", "PrgP": "progressive_passes", "PrgC": "progressive_carries",
    "Tkl": "tackles", "Int": "interceptions", "Clr": "clearances", "Succ": "take_ons_won",
}
POSITIONS = {"GK": "goalkeeper", "DF": "defender", "MF": "midfielder", "FW": "forward"}
REQUIRED_FIELDS = {
    "stats": {"Player", "Born", "Nation", "Squad", "Comp", "Pos", "Min"},
    "players": {"player_id", "name", "first_name", "last_name", "date_of_birth",
                "country_of_citizenship"},
    "clubs": {"club_id", "name"},
    "games": {"game_id", "competition_id", "season", "date"},
    "appearances": {"player_id", "player_club_id", "game_id", "competition_id"},
    "valuations": {"player_id", "date", "market_value_in_eur"},
}
OPTIONAL_FIELDS = {"stats": {"Rk", "Cmp%", *METRICS}}
UNIQUE_KEYS = {"players": "player_id", "clubs": "club_id", "games": "game_id"}


def text_value(value):
    cleaned = " ".join((value or "").split())
    return "" if cleaned.casefold() in MISSING else cleaned


def decimal_value(value, label, *, integer=False):
    cleaned = text_value(value)
    if not cleaned:
        return None
    try:
        result = Decimal(cleaned.replace(",", ""))
    except InvalidOperation as error:
        raise ValueError(f"Invalid numeric value for {label}.") from error
    if not result.is_finite() or result < 0 or (integer and result != result.to_integral_value()):
        raise ValueError(f"Invalid numeric value for {label}.")
    return int(result) if integer else result


def per_90(value, minutes):
    if value is None or minutes is None or minutes == 0:
        return None
    return Decimal(value) * 90 / minutes


def prepare(tables, score, *, club_aliases=None, nation_aliases=None, reviewed=None,
            competition_id="GB1", stats_competition="eng Premier League"):
    """Validate, resolve identities, and attach typed metrics to an integration batch."""
    cleaned = {}
    duplicate_rows = Counter()
    for table, required in REQUIRED_FIELDS.items():
        rows = []
        seen = set()
        source_ids = set()
        for row in tables[table]:
            if required - row.keys() or None in row:
                raise ValueError(f"Malformed or missing columns in {table}.")
            retained = required | OPTIONAL_FIELDS.get(table, set())
            row = {key: text_value(value) for key, value in row.items()
                   if key in retained and key != "Rk"}
            key = tuple(sorted(row.items()))
            if key in seen:
                duplicate_rows[table] += 1
                continue
            seen.add(key)
            if table in UNIQUE_KEYS:
                source_id = row[UNIQUE_KEYS[table]]
                if not source_id or source_id in source_ids:
                    raise ValueError(f"Missing or conflicting source ID in {table}.")
                source_ids.add(source_id)
            if table == "stats":
                birth = decimal_value(row["Born"], "Born", integer=True)
                if not row["Player"] or not row["Squad"] or not row["Comp"]:
                    raise ValueError("A statistics row is missing its player, club or competition.")
                row["Born"] = "" if birth is None else str(birth)
                if normalize(row["Comp"]) in {"eng premier league", "premier league"}:
                    row["Comp"] = "eng Premier League"
            if table == "players" and row["date_of_birth"]:
                row["date_of_birth"] = datetime.fromisoformat(row["date_of_birth"]).date().isoformat()
            if table == "valuations":
                amount = decimal_value(row["market_value_in_eur"], "valuation", integer=True)
                if amount is None or amount == 0:
                    continue
                row["market_value_in_eur"] = str(amount)
                row["date"] = date.fromisoformat(row["date"]).isoformat()
            rows.append(row)
        cleaned[table] = rows

    profiles, review = integrate(
        cleaned, score, club_aliases=club_aliases, nation_aliases=nation_aliases,
        reviewed=reviewed, competition_id=competition_id, stats_competition=stats_competition,
    )
    grain = set()
    for row in profiles:
        # The pipeline supplies the canonical club when a club alias resolves.
        key = (row["transfermarkt_id"] or (normalize(row["Player"]), row["Born"]),
               normalize(row["Squad"]), row["Comp"], row["season"])
        if key in grain:
            raise ValueError("Conflicting club-season statistics rows require review.")
        grain.add(key)
        row["birth_year"] = int(row["Born"]) if row["Born"] else None
        row["nationality"] = row["Nation"].split(" ")[-1].upper() or None
        role = row["Pos"].split(",", 1)[0].strip().upper()
        row["position_group"] = POSITIONS.get(role)
        row["minutes"] = decimal_value(row["Min"], "minutes", integer=True)
        for column, metric in METRICS.items():
            number = decimal_value(row.get(column), column, integer=column != "xG")
            row[metric] = number
            row[f"{metric}_per90"] = per_90(number, row["minutes"])
        completion = decimal_value(row.get("Cmp%"), "pass completion percentage")
        if completion is not None and completion > 100:
            raise ValueError("Pass completion percentage exceeds 100.")
        row["pass_completion_pct"] = completion

    return cleaned, profiles, review, dict(duplicate_rows)

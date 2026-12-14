"""Verified FBref source bindings and reusable comparison definitions."""

from dataclasses import dataclass
from decimal import Decimal

TEMPLATES = {
    "st": ("Striker", "forward", "npg npxg conversion shots sot finishing assists keys box_touches aerial takeons"),
    "wing": ("Winger", "forward", "npg xag keys sca carries takeons takeon_pct box_carries box_crosses received"),
    "cam": ("Attacking midfielder", "midfielder", "assists xag keys sca progress box_passes through carries takeons npg"),
    "cm": ("Central midfielder", "midfielder", "pass_pct progress final_third carries keys tackles interceptions recoveries dispossessed"),
    "cdm": ("Defensive midfielder", "midfielder", "tackles_won interceptions recoveries blocks dribblers aerial pass_pct progress dispossessed"),
    "cb": ("Centre-back", "defender", "tackles_won interceptions clearances blocks aerial dribblers pass_pct progress errors"),
    "fb": ("Full-back or wing-back", "defender", "tackles_won interceptions dribblers recoveries carries progress box_crosses keys xag takeons"),
    "gk": ("Goalkeeper", "goalkeeper", "save_pct conceded psxg clean_sheets penalty_save crosses_stopped sweeps launched distance"),
}

MINIMUM_SAMPLE = 5
DEFAULT_MINUTES = 900

@dataclass(frozen=True)
class Metric:
    name: str
    category: str
    columns: tuple[str, ...]
    operation: str
    direction: str = "higher"

    @property
    def unit(self):
        return {"rate": "per 90", "difference": "per 90", "ratio": "%", "percentage": "%", "distance": "yards"}[self.operation]

    @property
    def formula(self):
        source = self.columns
        return {
            "rate": f"{source[0]} × 90 / Min",
            "difference": f"({' − '.join(source)}) × 90 / Min",
            "ratio": f"{source[0]} × 100 / {source[-1]}",
            "percentage": source[0],
            "distance": source[0],
        }[self.operation]

    @property
    def description(self):
        return f"{self.name} ({self.unit}); calculated from {self.formula}."

    def value(self, fields, minutes):
        inputs = [fields.get(column) for column in self.columns]
        if any(value is None for value in inputs):
            return None
        first, *rest = [Decimal(str(value)) for value in inputs]
        if self.operation in {"rate", "difference"}:
            return (first - sum(rest)) * 90 / minutes if minutes else None
        if self.operation == "ratio":
            return first * 100 / rest[0] if rest[0] else None
        return first


def metric(name, category, column, operation="rate", direction="higher"):
    return Metric(name, category, tuple(column.split("|")), operation, direction)


SHOOTING = "Shooting and finishing"
PASSING = "Passing and distribution"
CREATIVITY = "Creativity and chance creation"
POSSESSION = "Possession and dribbling"
DEFENCE = "Defensive contributions"
KEEPING = "Goalkeeping"

METRICS = {
    "npg": metric("Non-penalty goals", SHOOTING, "G-PK"),
    "npxg": metric("Non-penalty xG", SHOOTING, "npxG"),
    "conversion": metric("Non-penalty conversion", SHOOTING, "G-PK|Sh", "ratio"),
    "shots": metric("Shots", SHOOTING, "Sh"),
    "sot": metric("Shots on target", SHOOTING, "SoT|Sh", "ratio"),
    "finishing": metric("Goals minus npxG", SHOOTING, "G-PK|npxG", "difference"),
    "assists": metric("Assists", CREATIVITY, "Ast"),
    "keys": metric("Key passes", CREATIVITY, "KP"),
    "box_touches": metric("Opposition box touches", POSSESSION, "Att Pen"),
    "aerial": metric("Aerial duels won", "Aerial ability", "Won%", "percentage"),
    "takeons": metric("Successful take-ons", POSSESSION, "Succ"),
    "xag": metric("Expected assisted goals", CREATIVITY, "xAG"),
    "sca": metric("Shot-creating actions", CREATIVITY, "SCA"),
    "carries": metric("Progressive carries", POSSESSION, "PrgC"),
    "takeon_pct": metric("Take-on success", POSSESSION, "Succ|Att_stats_possession", "ratio"),
    "box_carries": metric("Carries into the box", POSSESSION, "CPA"),
    "box_crosses": metric("Crosses into the box", CREATIVITY, "CrsPA"),
    "received": metric("Progressive passes received", POSSESSION, "PrgR"),
    "progress": metric("Progressive passes", PASSING, "PrgP"),
    "box_passes": metric("Passes into the box", PASSING, "PPA"),
    "through": metric("Through balls", PASSING, "TB"),
    "pass_pct": metric("Pass completion", PASSING, "Cmp|Att", "ratio"),
    "final_third": metric("Final-third passes", PASSING, "1/3"),
    "tackles": metric("Tackles", DEFENCE, "Tkl"),
    "interceptions": metric("Interceptions", DEFENCE, "Int"),
    "recoveries": metric("Ball recoveries", DEFENCE, "Recov"),
    "dispossessed": metric("Dispossessions", POSSESSION, "Dis", direction="lower"),
    "tackles_won": metric("Tackles won", DEFENCE, "TklW"),
    "blocks": metric("Blocks", DEFENCE, "Blocks_stats_defense"),
    "dribblers": metric("Dribblers tackled", DEFENCE, "Tkl%", "percentage"),
    "clearances": metric("Clearances", DEFENCE, "Clr"),
    "errors": metric("Errors leading to a shot", DEFENCE, "Err", direction="lower"),
    "save_pct": metric("Save percentage", KEEPING, "Save%", "percentage"),
    "conceded": metric("Goals conceded", KEEPING, "GA", direction="lower"),
    "psxg": metric("Post-shot xG minus goals", KEEPING, "PSxG+/-"),
    "clean_sheets": metric("Clean sheet share", KEEPING, "CS|Starts_stats_keeper", "ratio"),
    "penalty_save": metric("Penalty saves per faced", KEEPING, "PKsv|PKatt_stats_keeper", "ratio"),
    "crosses_stopped": metric("Crosses stopped", KEEPING, "Stp|Opp", "ratio"),
    "sweeps": metric("Actions outside the box", KEEPING, "#OPA"),
    "launched": metric("Launched pass completion", KEEPING, "Cmp_stats_keeper_adv|Att_stats_keeper_adv", "ratio"),
    "distance": metric("Defensive action distance", KEEPING, "AvgDist", "distance", "context"),
}
SOURCE_COLUMNS = frozenset(column for item in METRICS.values() for column in item.columns)


def midrank(value, reference, direction):
    lower = sum(item < value for item in reference)
    tied = sum(item == value for item in reference)
    return percentile_from_counts(lower, tied, len(reference), direction)


def percentile_from_counts(lower, tied, size, direction):
    base = Decimal(100) * (Decimal(lower) + Decimal(tied) / 2) / size
    return 100 - base if direction == "lower" else base

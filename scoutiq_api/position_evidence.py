"""Recorded starting position distributions scoped to a performance profile."""
from collections import Counter, defaultdict

from pydantic import BaseModel
from sqlalchemy import func, select

from scoutiq_db.models import LineupStart

FAMILIES = {
    "Goalkeeper": "gk", "Centre-Back": "cb", "Sweeper": "cb",
    "Left-Back": "fb", "Right-Back": "fb", "Left Wing-Back": "fb", "Right Wing-Back": "fb",
    "Defensive Midfield": "cdm", "Central Midfield": "cm", "Attacking Midfield": "cam",
    "Left Midfield": "wing", "Right Midfield": "wing", "Left Winger": "wing", "Right Winger": "wing",
    "Centre-Forward": "st", "Second Striker": "st",
}


class PositionStartCount(BaseModel):
    position: str
    family: str | None
    starts: int
    share: float
    established: bool


class PositionEvidence(BaseModel):
    confidence: str
    total_starts: int
    primary_position: str | None
    primary_family: str | None
    families: dict[str, int]
    distribution: list[PositionStartCount]
    source: str = "Transfermarkt-derived domestic starts linked to appearances"


def summarize_positions(starts, preferred=None):
    counts = Counter()
    total = sum(starts.values())
    for position, count in starts.items():
        if position in FAMILIES:
            counts[FAMILIES[position]] += count
    supported = {family: n for family,n in counts.items() if n >= 3 and n / total >= .20}
    # Keep the existing split/secondary bar, with a five-start evidence floor.
    # If no family has five starts, require two established families.
    conflicting = "gk" in counts and len(counts) > 1
    if conflicting or total < 5 or (max(supported.values(), default=0) < 5 and len(supported) < 2):
        supported = {}
    order = sorted(starts, key=lambda position: (-starts[position], position))
    primary = min(supported, key=lambda family: (-supported[family], family != preferred, family), default=None)
    position = next((name for name in order if FAMILIES.get(name) == primary and primary), None)
    return PositionEvidence(
        confidence="conflicting" if conflicting else "recorded_starts" if primary else "insufficient" if total else "missing",
        total_starts=total, primary_position=position, primary_family=primary, families=supported,
        distribution=[PositionStartCount(position=name,family=FAMILIES.get(name),starts=starts[name],
                                         share=starts[name]/total,
                                         established=FAMILIES.get(name) in supported and starts[name]>=3
                                         and starts[name]/total>=.20)
                      for name in order],
    )


def start_counts(session, ids=None):
    statement = select(LineupStart.profile_id, LineupStart.position, func.count()).group_by(
        LineupStart.profile_id,LineupStart.position)
    if ids is not None:
        statement = statement.where(LineupStart.profile_id.in_(ids))
    result = defaultdict(dict)
    for profile_id,position,count in session.execute(statement):
        result[profile_id][position] = count
    return result

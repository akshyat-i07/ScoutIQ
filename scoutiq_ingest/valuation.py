"""Select a dated market estimate without looking ahead."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Observation:
    date: date
    eur: int


def snapshot(
    observations: list[Observation], cutoff: date, max_age_days: int
) -> tuple[str, Observation | None]:
    eligible = [item for item in observations if item.date <= cutoff and item.eur > 0]
    if not eligible:
        return "missing", None
    latest_date = max(item.date for item in eligible)
    latest = {item for item in eligible if item.date == latest_date}
    if len(latest) > 1:
        return "conflict", None
    observation = latest.pop()
    if (cutoff - observation.date).days > max_age_days:
        return "stale", observation
    return "available", observation

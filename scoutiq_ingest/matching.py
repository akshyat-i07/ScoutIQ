"""Resolve identity using independent historical club evidence."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Callable


def normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(re.sub(r"[^\w]+", " ", plain).split())


@dataclass(frozen=True)
class Player:
    source_id: str
    names: tuple[str, ...]
    birth_year: int | None
    nations: frozenset[str]
    clubs: frozenset[str]


@dataclass(frozen=True)
class Decision:
    status: str
    source_id: str | None = None
    suggestions: tuple[tuple[str, float], ...] = ()


def rapidfuzz_score(left: str, right: str) -> float:
    from rapidfuzz.fuzz import WRatio

    return WRatio(left, right)


def resolve(
    row: Player, candidates: list[Player], score: Callable[[str, str], float]
) -> Decision:
    names = {normalize(name) for name in row.names if normalize(name)}
    same_club = [candidate for candidate in candidates if row.clubs & candidate.clubs]
    eligible = [
        candidate for candidate in same_club
        if row.birth_year is None
        or candidate.birth_year is None
        or row.birth_year == candidate.birth_year
    ]
    exact = [
        candidate for candidate in eligible
        if names.intersection(map(normalize, candidate.names))
    ]
    if len(exact) == 1:
        candidate = exact[0]
        conflict = row.nations and candidate.nations and not row.nations & candidate.nations
        if row.birth_year is not None and candidate.birth_year == row.birth_year and not conflict:
            return Decision("exact", candidate.source_id)

    ranked = []
    for candidate in eligible:
        aliases = [normalize(name) for name in candidate.names if normalize(name)]
        similarity = max((score(name, alias) for name in names for alias in aliases), default=0)
        if similarity >= 70 or candidate in exact:
            ranked.append((candidate.source_id, round(similarity, 2)))
    ranked.sort(key=lambda item: (-item[1], item[0]))
    return Decision("review" if ranked else "unmatched", suggestions=tuple(ranked[:5]))

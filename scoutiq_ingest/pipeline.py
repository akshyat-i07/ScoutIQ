"""Adapt historical CSV records into the matching and valuation model."""

import csv
from collections import defaultdict
from datetime import date

from .matching import Decision, Player, normalize, resolve
from .valuation import Observation, snapshot


def read_rows(lines):
    return list(csv.DictReader(lines))


def integrate(
    tables, score, cutoff=date(2025, 5, 30), max_age_days=180, *,
    club_aliases=None, nation_aliases=None, reviewed=None,
    competition_id="GB1", stats_competition="eng Premier League",
):
    club_ids = {normalize(row["name"]): row["club_id"] for row in tables["clubs"]}
    clubs_by_id = {row["club_id"]: row["name"] for row in tables["clubs"]}
    for alias, club_id in (club_aliases or {}).items():
        club_key = normalize(alias)
        if club_id not in clubs_by_id or club_ids.get(club_key, club_id) != club_id:
            raise ValueError("Club alias conflicts with the club catalogue.")
        club_ids[club_key] = club_id
    games = {
        row["game_id"] for row in tables["games"]
        if row["competition_id"] == competition_id and row["season"] == "2024"
    }
    stints = defaultdict(set)
    for row in tables["appearances"]:
        if row["game_id"] in games and row["competition_id"] == competition_id:
            stints[row["player_id"]].add(row["player_club_id"])

    candidates = [
        Player(
            row["player_id"], (row["name"], f'{row["first_name"]} {row["last_name"]}'),
            int(row["date_of_birth"][:4]) if row["date_of_birth"] else None,
            frozenset(filter(None, (normalize(row["country_of_citizenship"]),))),
            frozenset(stints[row["player_id"]]),
        )
        for row in tables["players"] if row["player_id"] in stints
    ]
    candidates_by_id = {candidate.source_id: candidate for candidate in candidates}
    values = defaultdict(list)
    for row in tables["valuations"]:
        if row["market_value_in_eur"]:
            values[row["player_id"]].append(
                Observation(date.fromisoformat(row["date"]), int(row["market_value_in_eur"]))
            )

    profiles, review = [], []
    nations = {"esp": "spain", "eng": "england", **(nation_aliases or {})}
    for row in tables["stats"]:
        if normalize(row["Comp"]) not in {normalize(stats_competition), normalize(stats_competition.split(" ", 1)[-1])}:
            continue
        club = club_ids.get(normalize(row["Squad"]))
        country = nations.get(normalize(row["Nation"]).split(" ")[-1])
        subject = Player(
            "", (row["Player"],), int(row["Born"]) if row["Born"] else None,
            frozenset({country} if country else ()), frozenset({club} if club else ()),
        )
        decision = resolve(subject, candidates, score)
        review_key = (normalize(row["Player"]), row["Born"], club)
        approved_id = (reviewed or {}).get(review_key)
        if approved_id is not None:
            approved = candidates_by_id.get(approved_id)
            if (
                approved is None or club not in approved.clubs
                or (subject.birth_year is not None and approved.birth_year is not None
                    and subject.birth_year != approved.birth_year)
                or (decision.source_id is not None and decision.source_id != approved_id)
            ):
                raise ValueError("Reviewed identity conflicts with verified source evidence.")
            decision = Decision("manual", approved_id)
        value_status, observation = (
            snapshot(values[decision.source_id], cutoff, max_age_days)
            if decision.source_id else ("unlinked", None)
        )
        profiles.append({
            **row, "Squad": clubs_by_id.get(club, row["Squad"]),
            "season": "2024-25", "transfermarkt_id": decision.source_id,
            "identity_status": decision.status, "valuation_status": value_status,
            "valuation_date": observation.date if observation else None,
            "valuation_eur": observation.eur if value_status == "available" else None,
        })
        for source_id, similarity in decision.suggestions:
            candidate = candidates_by_id[source_id]
            review.append({
                "player": row["Player"], "club": row["Squad"], "birth_year": row["Born"],
                "candidate_id": source_id, "candidate_name": candidate.names[0],
                "candidate_birth_year": candidate.birth_year,
                "candidate_citizenship": ", ".join(sorted(candidate.nations)),
                "name_similarity": similarity,
            })
    return profiles, review



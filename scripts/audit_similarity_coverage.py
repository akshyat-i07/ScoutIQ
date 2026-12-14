"""Audit historical similarity availability for every active profile, read only."""
import argparse
import csv
from collections import Counter
from pathlib import Path

import numpy as np
from sqlalchemy.orm import Session

from scoutiq_api.analysis_roles import assess_compatibility, resolve_role
from scoutiq_api.queries import performance_query
from scoutiq_api.similarity import InsufficientData, RANKING_WEIGHTS, fit_space, rank_neighbors
from scoutiq_api.similarity_dimensions import group_space, observed_vector
from scoutiq_db.config import database_engine
from scoutiq_db.models import Season
from scoutiq_ingest.metrics import DEFAULT_MINUTES


def audit(rows, minimum, adaptive):
    roles = {row[0].id: resolve_role(row[0]) for row in rows}
    pools = {}
    counts = Counter()
    own_stints = Counter()
    for stats, _, _, competition, _, provider, _ in rows:
        if stats.minutes < minimum:
            continue
        counts[provider.id] += 1
        own_stints[provider.id, stats.player_id] += 1
        for role in roles[stats.id].roles:
            if assess_compatibility(role.template, roles[stats.id]).eligible:
                pools.setdefault((provider.id, role.template), []).append(
                    (stats, competition.id, observed_vector(stats, role.template)))
    for stats, player, _, competition, _, provider, _ in rows:
        role = roles[stats.id]
        initial = counts[provider.id] - own_stints[provider.id, player.id]
        pool = pools.get((provider.id, role.template), [])
        candidates = [item for item in pool if item[0].player_id != player.id]
        output = dict(profile_id=stats.id, player=player.display_name, league=competition.name,
                      position=stats.position, role=role.template, basis=role.basis, minutes=stats.minutes,
                      initial=initial, compatible=len(candidates), complete=0, strict=0, final=0, adaptive=False, reason="")
        if stats.minutes < minimum:
            output["reason"] = "reference_minutes"
        elif role.basis == "broad_fallback":
            output["reason"] = "reference_role_evidence"
        else:
            target = observed_vector(stats, role.template)
            try:
                space = fit_space(target, [item[2] for item in pool])
                groups = group_space(role.template, space)
            except InsufficientData as error:
                output["reason"] = str(error)
            else:
                output["complete"] = sum(bool(np.isfinite(vector[space.columns]).all()) for _, _, vector in candidates)
                ranked = rank_neighbors(space, ((s.id, s.player_id, vector) for s, _, vector in candidates),
                                        stats.player_id, 10, weights=RANKING_WEIGHTS["balanced"], groups=groups,
                                        same_league_ids={s.id for s, league, _ in candidates if league == competition.id},
                                        **({"adaptive": True} if adaptive else {}))
                output["final"] = len(ranked)
                output["strict"] = sum(not getattr(item, "exploratory", False) for item in ranked)
                output["adaptive"] = output["final"] > output["strict"]
                if not ranked:
                    output["reason"] = "agreement_threshold" if output["complete"] else "candidate_feature_coverage"
        yield output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--minimum", type=int, default=DEFAULT_MINUTES)
    parser.add_argument("--adaptive", action="store_true")
    args = parser.parse_args()
    with Session(database_engine()) as session:
        rows = session.execute(performance_query().where(Season.label == "2024-25")).all()
    results = list(audit(rows, args.minimum, args.adaptive))
    with args.output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    print(len(results), [sum(r["final"] >= k for r in results) for k in (1, 5, 10)],
          "adaptive", sum(r["adaptive"] for r in results), Counter(r["reason"] for r in results if r["reason"]))


if __name__ == "__main__":
    main()

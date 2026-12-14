"""Read-only full-snapshot similarity regression evaluation."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from scoutiq_api.analysis_roles import assess_compatibility, resolve_role
from scoutiq_api.queries import performance_query
from scoutiq_api.similarity import InsufficientData, RANKING_WEIGHTS, fit_space, rank_neighbors
from scoutiq_api.similarity_dimensions import feature_ids, group_space, observed_vector
from scoutiq_db.config import database_engine
from scoutiq_db.models import ExternalPlayerIdentity, MarketValuation, PlayerSeasonStats, Season
from scoutiq_ingest.metrics import DEFAULT_MINUTES


def fingerprint(rows):
    digest = sha256()
    for stats, player, club, league, season, provider, release in rows:
        record = (stats.id, player.id, player.display_name, player.birth_year, stats.position, stats.minutes,
                  club.id, club.name, league.id, league.name, season.label, provider.code, release.release, release.fingerprint,
                  stats.metric_observations)
        digest.update(json.dumps(record, sort_keys=True, default=str).encode())
    return digest.hexdigest()


def evaluate(rows, compatibility, *, role_resolver=resolve_role, reference_ids=None,
             recruitment_ids=None):
    profiles = {row[0].id: row for row in rows}
    roles = {key: role_resolver(row[0]) for key, row in profiles.items()}
    populations, pools = {}, {}
    for key, (stats, _, _, league, _, provider, _) in profiles.items():
        if stats.minutes < DEFAULT_MINUTES:
            continue
        populations.setdefault(provider.id, []).append(stats.player_id)
        for lens in roles[key].roles:
            if not assess_compatibility(lens.template, roles[key]).eligible:
                continue
            evidence = compatibility(lens.template, roles[key], stats)
            pools.setdefault((provider.id, lens.template), []).append(
                (key, stats.player_id, observed_vector(stats, lens.template), league.id, evidence))
    for key, (stats, player, club, league, _, provider, _) in profiles.items():
        if reference_ids is not None and key not in reference_ids:
            continue
        start = perf_counter()
        role = roles[key]
        pool = pools.get((provider.id, role.template), [])
        candidates = [item for item in pool if item[1] != player.id and item[4].eligible
                      and (recruitment_ids is None or item[0] in recruitment_ids)]
        entry = dict(profile_id=key, player_id=player.id, name=player.display_name, club=club.name,
                     league=league.name, birth_year=player.birth_year, minutes=stats.minutes, position=stats.position,
                     role=role.model_dump(), initial=sum(p != player.id for p in populations.get(provider.id, [])),
                     compatible=0, complete=0, features=[], modes={}, reason=None)
        if stats.minutes < DEFAULT_MINUTES:
            entry["reason"] = "reference_minutes"
        elif role.basis == "broad_fallback":
            entry["reason"] = "reference_role_evidence"
        else:
            entry["compatible"] = len(candidates)
            target = observed_vector(stats, role.template)
            entry["reference_feature_counts"] = [int(np.isfinite(target).sum()), len(target)]
            try:
                space = fit_space(target, [candidate[2] for candidate in pool])
                groups = group_space(role.template, space)
            except InsufficientData as error:
                entry["reason"] = str(error)
            else:
                labels = [feature_ids(role.template)[i] for i in space.columns]
                entry["features"] = labels
                entry["complete"] = sum(bool(np.isfinite(item[2][space.columns]).all()) for item in candidates)
                entry["cohort_size"] = space.reference_size
                same = {item[0] for item in candidates if item[3] == league.id}
                candidate_by_id = {item[0]:item for item in candidates}
                fit_ms = (perf_counter() - start) * 1000
                for mode, weights in RANKING_WEIGHTS.items():
                    rank_start = perf_counter()
                    result = rank_neighbors(space, (item[:3] for item in candidates), player.id, 10,
                                            weights=weights, same_league_ids=same, groups=groups, adaptive=True)
                    warnings = Counter()
                    if not result:
                        warnings["no_defensible_match"] += 1
                    recs = []
                    for rec in result:
                        rid = rec.profile_id
                        candidate, identity, candidate_club, candidate_league, *_ = profiles[rid]
                        raw = candidate_by_id[rid][2][space.columns]
                        groups_agree = dict(rec.group_agreement)
                        if min(groups_agree.values()) < .4:
                            warnings["large_group_gap"] += 1
                        if rec.exploratory:
                            warnings["exploratory"] += 1
                        if (stats.position == "goalkeeper") != (candidate.position == "goalkeeper"):
                            warnings["goalkeeper_mix"] += 1
                        if not candidate_by_id[rid][4].eligible:
                            warnings["role_conflict"] += 1
                        if not all(np.isfinite([rec.score, rec.style_similarity, rec.performance_similarity,
                                                rec.league_compatibility, rec.ranking_score, *raw])):
                            warnings["invalid_number"] += 1
                        root = np.sqrt(groups.axis_weights)
                        contribution = (space.target * rec.scaled * groups.axis_weights
                                        / (np.linalg.norm(space.target * root) * np.linalg.norm(rec.scaled * root)))
                        recs.append(dict(id=rid, player_id=identity.id, name=identity.display_name,
                                         club=candidate_club.name, league=candidate_league.name,
                                         position=candidate.position, role=roles[rid].template,
                                         compatibility=candidate_by_id[rid][4].model_dump(),
                                         raw=raw.tolist(), z=rec.scaled.tolist(), contributions=contribution.tolist(),
                                         cosine=rec.score, style=rec.style_similarity, agreement=rec.performance_similarity,
                                         league_match=rec.league_compatibility, score=rec.ranking_score,
                                         groups=groups_agree, exploratory=rec.exploratory))
                    if len({r["player_id"] for r in recs}) != len(recs):
                        warnings["duplicate_identity"] += 1
                    if sorted(recs, key=lambda r: (r["exploratory"], -r["score"], r["id"])) != recs:
                        warnings["ordering"] += 1
                    entry["modes"][mode] = dict(results=recs, warnings=warnings,
                                               reason=None if result else "no_defensible_match",
                                               elapsed_ms=fit_ms+(perf_counter()-rank_start)*1000)
                entry.update(target_raw=target[space.columns].tolist(), target_z=space.target.tolist(),
                             axis_weights=groups.axis_weights.tolist())
                if not entry["modes"]["balanced"]["results"]:
                    entry["reason"] = "no_defensible_match"
        entry["elapsed_ms"] = (perf_counter()-start)*1000
        yield entry


def v1(template, role, stats):
    return assess_compatibility(template, role)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--version", choices=("v1", "v2"), default="v1")
    args = parser.parse_args()
    compatibility = v1
    if args.version == "v2":
        from scripts.similarity_v2 import experimental_compatibility
        compatibility = experimental_compatibility
    with Session(database_engine()) as session:
        session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        rows = session.execute(performance_query().where(Season.label == "2024-25")
                               .order_by(PlayerSeasonStats.id)).all()
        metadata = dict(version=args.version, database=session.scalar(text("SELECT current_database()")),
                        revision=session.scalar(text("SELECT version_num FROM alembic_version")),
                        identities=session.scalar(select(func.count()).select_from(ExternalPlayerIdentity)),
                        valuations=session.scalar(select(func.count()).select_from(MarketValuation)),
                        snapshot=fingerprint(rows), min_minutes=DEFAULT_MINUTES, top_k=10,
                        leagues=sorted({row[3].name for row in rows}), weights=RANKING_WEIGHTS)
        totals = Counter()
        with gzip.open(args.output, "wt", encoding="utf8") as output:
            output.write(json.dumps({"metadata":metadata})+"\n")
            for entry in evaluate(rows, compatibility):
                output.write(json.dumps(entry, allow_nan=False, ensure_ascii=False)+"\n")
                for mode in RANKING_WEIGHTS:
                    count = len(entry["modes"].get(mode, {}).get("results", []))
                    totals[mode, "profiles"] += 1
                    totals[mode, "with_results"] += count > 0
                    totals[mode, "results"] += count
        print(metadata)
        print(dict(totals))


if __name__ == "__main__":
    main()



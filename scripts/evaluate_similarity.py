"""Read-only descriptive evaluation on the configured local 2024–25 database."""

from collections import Counter, defaultdict
from hashlib import sha256
from statistics import mean

import numpy as np
from scipy.stats import rankdata
from sqlalchemy.orm import Session

from scoutiq_api.analysis_roles import assess_compatibility, resolve_role
from scoutiq_api.queries import performance_query
from scoutiq_api.similarity import InsufficientData, fit_space
from scoutiq_api.similarity_dimensions import DIMENSIONS, group_space, observed_vector
from scoutiq_db.config import database_engine
from scoutiq_db.models import Season
from scoutiq_ingest.metrics import METRICS


def cosine(matrix, target):
    denominator = np.linalg.norm(matrix, axis=1) * np.linalg.norm(target)
    return np.divide(matrix @ target, denominator, out=np.zeros(len(matrix)), where=denominator > 0)


def complete_space(pool, target, scaling):
    raw = np.vstack([item[2] for item in pool])
    space = fit_space(target, raw, scaling=scaling)
    present = np.isfinite(raw[:, space.columns]).all(axis=1)
    return space, raw[present][:, space.columns], [item for item, keep in zip(pool, present) if keep]


def percentiles(raw):
    return 2 * (rankdata(raw, axis=0, method="average") - .5) / len(raw) - 1


def top_ten(scores, valid, pool):
    ordered = np.lexsort((np.asarray([x[0].id for x in pool]), -scores))
    return list(dict.fromkeys(pool[i][0].player_id for i in ordered if valid[i]))[:10]


def evaluate(rows):
    roles = {row[0].id: resolve_role(row[0]) for row in rows}
    observations = Counter()
    samples = defaultdict(list)
    total = 0
    for profile, _, _, league, *_ in rows:
        if profile.minutes < 900:
            continue
        total += 1
        fields = profile.metric_observations or {}
        observations.update(key for key, metric in METRICS.items() if metric.value(fields, profile.minutes) is not None)
        for role in roles[profile.id].roles:
            samples[(league.name, role.template)].append(profile)
    print("Observed metric values among", total, "profiles with at least 900 minutes:", dict(sorted(observations.items())))
    print("Profile diagnostics:", len({row[0].player_id for row in rows}), "players,", len(rows), "stints,",
          sum(row[0].minutes < 450 for row in rows), "under 450 minutes,",
          sum(role.basis == "broad_fallback" for role in roles.values()), "uncertain roles")
    pools = defaultdict(list)
    for profile, _, _, league, *_ in rows:
        if profile.minutes >= 900:
            for item in roles[profile.id].roles:
                if assess_compatibility(item.template, roles[profile.id]).eligible:
                    pools[item.template].append((profile, league.name, observed_vector(profile, item.template)))
    overlaps, availability = defaultdict(list), defaultdict(list)
    data_failures = Counter()
    sampled = set()
    evaluated = Counter()
    for (league, template), profiles in sorted(samples.items()):
        # Predefined identity-level hash holdout; no search targeting names.
        order = sorted(profiles, key=lambda p: sha256(f"scoutiq-holdout:{p.player_id}".encode()).digest())
        reference = next((p for p in order if p.player_id not in sampled), None)
        if reference is None:
            continue
        sampled.add(reference.player_id)
        target = observed_vector(reference, template)
        pool = [item for item in pools[template] if item[0].player_id != reference.player_id]
        try:
            space, raw, complete = complete_space(pool, target, "standard")
            groups = group_space(template, space)
            robust, robust_raw, _ = complete_space(pool, target, "robust")
        except InsufficientData:
            data_failures[template] += 1
            continue
        evaluated[template] += 1
        z = space.scaler.transform(raw)
        weighted = np.sqrt(groups.axis_weights)
        signed = cosine(z * weighted, space.target * weighted)
        gaps = np.vstack([groups.gaps(space.target, vector) for vector in z])
        valid = np.array([groups.agrees(gap) for gap in gaps]) & (signed > 0)
        baseline = set(top_ten(signed, valid, complete))
        availability["selected"].append(len(baseline))
        for cutoff in (1.5, 2.0, 2.5):
            allowed = (gaps.max(axis=1) <= cutoff) & (np.average(gaps, axis=1, weights=groups.weights) <= 1.25)
            availability[f"group cap {cutoff:g}"].append(len(top_ten(signed, allowed & (signed > 0), complete)))
        actual = target[space.columns]
        pct = percentiles(np.vstack([raw, actual]))
        domestic = np.full_like(pct, np.nan)
        leagues = np.array([item[1] for item in complete] + [league])
        for subset in set(leagues):
            mask = leagues == subset
            if mask.sum() >= 5:
                domestic[mask] = percentiles(np.vstack([raw, actual])[mask])
        # Domestic ranks compare relative standing within explicitly sized peer groups.
        variants = {
            "standard cosine": cosine(z, space.target),
            "weighted cosine without gate": signed,
            "standard Euclidean": -np.linalg.norm(z - space.target, axis=1),
            "weighted Euclidean": -np.linalg.norm((z - space.target) * weighted, axis=1),
            "robust cosine": cosine(robust.scaler.transform(robust_raw), robust.target),
            "pooled percentiles cosine": cosine(pct[:-1], pct[-1]),
            "domestic percentiles cosine": cosine(domestic[:-1], domestic[-1]),
            "group agreement only": -np.average(np.log1p(gaps), axis=1, weights=groups.weights),
        }
        for name, values in variants.items():
            finite = np.isfinite(values)
            if name == "domestic percentiles cosine":
                finite &= np.isfinite(domestic[:-1]).all(axis=1) & np.isfinite(domestic[-1]).all()
            alternate = set(top_ten(values, finite, complete))
            if alternate:
                overlaps[name].append(len(alternate & baseline))
    print("Stratified identities sampled:", len(sampled), "roles assessed:", dict(evaluated), "insufficient:", dict(data_failures))
    for name, counts in sorted(availability.items()):
        print(name, "mean returned", round(mean(counts), 2), "empty", counts.count(0))
    for name, counts in sorted(overlaps.items()):
        print(name, "mean intersection with selected top ten", round(mean(counts), 2), "searches", len(counts))


if __name__ == "__main__":
    with Session(database_engine()) as session:
        rows = session.execute(performance_query().where(Season.label == "2024-25")).all()
        evaluate(rows)

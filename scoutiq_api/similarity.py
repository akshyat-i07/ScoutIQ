"""Common feature-space preprocessing and deterministic nearest neighbours."""

from dataclasses import dataclass
from math import ceil
from typing import Literal

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity, euclidean_distances
from sklearn.preprocessing import RobustScaler, StandardScaler

from scoutiq_ingest.metrics import METRICS

# Choose different aspects of a role instead of giving several votes to closely
# related measures such as goals, xG, shots and conversion.
FEATURES = {
    "st": ("npxg", "finishing", "keys", "box_touches", "aerial", "takeons"),
    "wing": ("npg", "xag", "carries", "takeon_pct", "box_crosses", "received"),
    "cam": ("xag", "through", "progress", "carries", "takeons", "npg"),
    "cm": ("pass_pct", "progress", "carries", "keys", "interceptions", "dispossessed"),
    "cdm": ("tackles_won", "interceptions", "recoveries", "aerial", "pass_pct", "progress"),
    "cb": ("tackles_won", "interceptions", "clearances", "aerial", "pass_pct", "progress"),
    "fb": ("tackles_won", "interceptions", "carries", "progress", "box_crosses", "takeons"),
    "gk": ("psxg", "crosses_stopped", "sweeps", "launched", "distance"),
}

COVERAGE = 0.8
MIN_COHORT = 5
EPSILON = 1e-12
RankingMode = Literal["pure", "balanced", "same_league"]
RANKING_WEIGHTS = {
    "pure": (1.0, 0.0, 0.0),
    "balanced": (0.70, 0.20, 0.10),
    "same_league": (0.55, 0.15, 0.30),
}


class InsufficientData(ValueError):
    """There is no usable shared feature space for this request."""


def feature_vector(profile, template):
    fields = profile.metric_observations or {}
    values = [METRICS[key].value(fields, profile.minutes) for key in FEATURES[template]]
    return np.array([float(value) if value is not None else np.nan for value in values])


@dataclass(frozen=True)
class FeatureSpace:
    columns: np.ndarray
    scaler: StandardScaler | RobustScaler
    reference_size: int
    target: np.ndarray


def fit_space(target, cohort, scaling="standard"):
    target = np.asarray(target, dtype=float)
    observed = np.isfinite(target)
    minimum = ceil(COVERAGE * target.size)
    if observed.sum() < minimum:
        raise InsufficientData("The reference profile has too few observed template features.")
    if len(cohort) < MIN_COHORT:
        raise InsufficientData("Fewer than five profiles meet the reference scope and minutes threshold.")

    cohort = np.asarray(cohort, dtype=float)
    valid_columns = []
    for index in np.flatnonzero(observed):
        values = cohort[:, index]
        present = values[np.isfinite(values)]
        if len(present) >= ceil(COVERAGE * len(cohort)) and np.ptp(present) > EPSILON:
            valid_columns.append(index)
    columns = np.array(valid_columns, dtype=int)
    if len(columns) < minimum:
        raise InsufficientData("Too few features have sufficient cohort coverage and variation.")

    shared = cohort[:, columns]
    complete = shared[np.isfinite(shared).all(axis=1)]
    if len(complete) < MIN_COHORT:
        raise InsufficientData("Fewer than five reference profiles have all retained features.")
    varying = np.ptp(complete, axis=0) > EPSILON
    if not varying.all():
        # Constants in the complete-case set are still uninformative.
        columns = columns[varying]
        complete = complete[:, varying]
    if len(columns) < minimum:
        raise InsufficientData("Too few retained features vary across the complete reference profiles.")

    scaler = StandardScaler() if scaling == "standard" else RobustScaler()
    scaler.fit(complete)
    scaled_target = scaler.transform(target[columns].reshape(1, -1))[0]
    if np.linalg.norm(scaled_target) <= EPSILON:
        raise InsufficientData("The reference profile has a zero-length scaled vector.")
    return FeatureSpace(columns, scaler, len(complete), scaled_target)


@dataclass(frozen=True)
class Neighbour:
    profile_id: int
    score: float
    scaled: np.ndarray
    style_similarity: float
    performance_similarity: float
    league_compatibility: float
    ranking_score: float
    group_agreement: tuple[tuple[str, float], ...] = ()
    exploratory: bool = False


def context_scores(cosine, target, scaled, same_league, weights):
    """Keep angular similarity separate from similarity in standardized radius."""
    style = (float(np.clip(cosine, -1, 1)) + 1) / 2
    radial_gap = abs(np.linalg.norm(target) - np.linalg.norm(scaled)) / np.sqrt(target.size)
    level = float(1 / (1 + radial_gap))
    league = float(same_league)
    return style, level, league, float(np.dot(weights, (style, level, league)))


def rank_neighbors(space, candidates, reference_player_id, limit, distance="cosine", *,
                   weights=RANKING_WEIGHTS["pure"], same_league_ids=frozenset(), groups=None, adaptive=False):
    """Candidates are (profile ID, player ID, raw vector), already recruiter-filtered."""
    eligible = []
    vectors = []
    for profile_id, player_id, raw in candidates:
        retained = raw[space.columns]
        if player_id != reference_player_id and np.isfinite(retained).all():
            eligible.append((profile_id, player_id))
            vectors.append(retained)
    if not eligible:
        return []
    scaled = space.scaler.transform(np.asarray(vectors))
    comparator = cosine_similarity if distance == "cosine" else euclidean_distances
    scores = comparator(scaled, space.target.reshape(1, -1))[:, 0]
    weighted_scores = scores
    if groups is not None:
        root_weights = np.sqrt(groups.axis_weights)
        weighted_scores = cosine_similarity(scaled * root_weights, (space.target * root_weights).reshape(1, -1))[:, 0]
    ranked = []
    for score, weighted_score, (profile_id, player_id), vector in zip(scores, weighted_scores, eligible, scaled):
        if np.linalg.norm(vector) <= EPSILON:
            continue
        agreement = ()
        exploratory = False
        if distance == "cosine":
            score = float(np.clip(score, -1, 1))
            components = context_scores(score, space.target, vector, profile_id in same_league_ids, weights)
            order = -score if weights == RANKING_WEIGHTS["pure"] else -components[-1]
            if groups is not None:
                gaps = groups.gaps(space.target, vector)
                if weighted_score <= 0:
                    continue
                exploratory = not groups.agrees(gaps)
                if exploratory and (not adaptive or not groups.agrees(gaps, exploratory=True)):
                    continue
                similarities = 1 / (1 + gaps)
                level = float(np.exp(np.average(np.log(similarities), weights=groups.weights)))
                style = (float(np.clip(weighted_score, -1, 1)) + 1) / 2
                league = float(profile_id in same_league_ids)
                components = style, level, league, float(np.dot(weights, (style, level, league)))
                agreement = tuple(zip(groups.names, map(float, similarities)))
                order = -components[-1]
        else:
            # Euclidean mode is retained for offline sensitivity testing.
            components = context_scores(0, space.target, vector, profile_id in same_league_ids, weights)
            order = float(score)
        ranked.append((exploratory, order, profile_id, player_id, float(score), vector, components, agreement))
    ranked.sort(key=lambda row: row[:3])
    found = set()
    results = []
    for exploratory, _, profile_id, player_id, score, vector, components, agreement in ranked:
        if player_id not in found:
            found.add(player_id)
            results.append(Neighbour(profile_id, score, vector, *components, agreement, exploratory))
            if len(results) == limit:
                break
    return results

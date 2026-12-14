"""Shared statistical dimensions for historical role-aware retrieval."""

from dataclasses import dataclass

import numpy as np

from scoutiq_ingest.metrics import METRICS

from .similarity import InsufficientData

# Each group receives one vote, split across its observed axes.
DIMENSIONS = {
    "st": {"Goal threat": ("npxg", "box_touches"), "Shooting": ("shots", "finishing"),
           "Creation": ("xag", "keys"), "Directness": ("carries", "takeons"), "Aerial": ("aerial",)},
    "wing": {"Goal threat": ("npxg", "box_touches"), "Creation": ("xag", "keys"),
             "Directness": ("carries", "takeons", "takeon_pct"), "Delivery": ("box_crosses", "received")},
    "cam": {"Goal threat": ("npxg", "box_touches"), "Creation": ("xag", "keys", "through"),
            "Progression": ("progress", "carries"), "Directness": ("takeons", "dispossessed")},
    "cm": {"Distribution": ("pass_pct", "progress"), "Carrying": ("carries", "dispossessed"),
           "Creation": ("keys", "xag"), "Defence": ("interceptions", "recoveries")},
    "cdm": {"Ball winning": ("tackles_won", "interceptions"), "Recovery": ("recoveries", "blocks"),
            "Distribution": ("pass_pct", "progress"), "Retention": ("carries", "dispossessed")},
    "cb": {"Defence": ("interceptions", "clearances", "tackles_won"), "Aerial": ("aerial",),
           "Distribution": ("pass_pct", "progress"), "Carrying": ("carries", "dispossessed")},
    "fb": {"Defence": ("tackles_won", "interceptions"), "Delivery": ("box_crosses", "xag"),
           "Carrying": ("carries", "takeons"), "Distribution": ("progress", "pass_pct")},
    "gk": {"Shot stopping": ("psxg",), "Cross handling": ("crosses_stopped",),
           "Distribution": ("launched",), "Sweeping": ("sweeps", "distance")},
}
MIN_DENOMINATORS = {"pass_pct": ("Att", 100), "takeon_pct": ("Att_stats_possession", 20),
                    "crosses_stopped": ("Opp", 30), "launched": ("Att_stats_keeper_adv", 30)}
# Standard deviation units in the pooled eligible role cohort.
MAX_GROUP_GAP = 2.0
MAX_MEAN_GAP = 1.25


def feature_ids(template):
    return tuple(key for features in DIMENSIONS[template].values() for key in features)


def observed_vector(profile, template):
    fields = profile.metric_observations or {}
    values = []
    for key in feature_ids(template):
        value = METRICS[key].value(fields, profile.minutes)
        if key in MIN_DENOMINATORS:
            column, minimum = MIN_DENOMINATORS[key]
            if float(fields.get(column) or 0) < minimum:
                value = None
        values.append(float(value) if value is not None else np.nan)
    return np.asarray(values)


@dataclass(frozen=True)
class GroupSpace:
    names: tuple[str, ...]
    columns: tuple[np.ndarray, ...]
    weights: np.ndarray
    axis_weights: np.ndarray

    def gaps(self, target, candidate):
        difference = np.square(target - candidate)
        return np.array([np.sqrt(difference[columns].mean()) for columns in self.columns])

    def agrees(self, gaps, *, exploratory=False):
        maximum, mean = (2.5, 1.5) if exploratory else (MAX_GROUP_GAP, MAX_MEAN_GAP)
        return gaps.max() <= maximum and np.average(gaps, weights=self.weights) <= mean


def group_space(template, space):
    keys = np.asarray(feature_ids(template))[space.columns]
    names = tuple(DIMENSIONS[template])
    columns = tuple(np.flatnonzero(np.isin(keys, DIMENSIONS[template][name])) for name in names)
    if any(not len(group) for group in columns):
        raise InsufficientData("At least one essential statistical dimension has no usable observations.")
    weights = np.array([1 + min(.5, np.abs(space.target[group]).mean() / 4) for group in columns])
    axis_weights = np.zeros(len(keys))
    for indices, weight in zip(columns, weights):
        axis_weights[indices] = weight / len(indices)
    return GroupSpace(names, columns, weights, axis_weights)

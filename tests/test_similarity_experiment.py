"""Regression tests for the offline compatibility experiment."""
from types import SimpleNamespace

from scoutiq_api.analysis_roles import resolve_role
from scripts.similarity_v2 import experimental_compatibility


def test_crossing_alone_does_not_resolve_conflicting_defender_evidence():
    profile = SimpleNamespace(position="defender", minutes=900, metric_observations={
        "CrsPA": 3, "PrgP": 35, "PrgC": 10, "Won%": 60, "Clr": 42, "Succ": 2, "xAG": .4,
    })
    role = resolve_role(profile)
    assert role.template == "fb"
    assert experimental_compatibility("fb", role, profile).status == "insufficient_evidence"
    profile.metric_observations.update(PrgC=20, Succ=9)
    assert experimental_compatibility("fb", resolve_role(profile), profile).eligible


def test_experiment_leaves_centre_back_and_goalkeeper_compatibility_intact():
    cb = SimpleNamespace(position="defender", minutes=900, metric_observations={
        "CrsPA": 2, "PrgP": 32, "PrgC": 20, "Won%": 60, "Clr": 42, "Succ": 9,
    })
    role = resolve_role(cb)
    assert experimental_compatibility("cb", role, cb).eligible
    assert experimental_compatibility("fb", role, cb).eligible
    assert experimental_compatibility("gk", role, cb).status == "incompatible"

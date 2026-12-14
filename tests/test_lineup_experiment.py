from collections import Counter
from types import SimpleNamespace

import pytest

from scoutiq_api.analysis_roles import assess_compatibility
from scripts.audit_lineup_profiles import profile_evidence
from scripts.audit_lineup_source import in_scope, key, recorded_start
from scripts.similarity_v3 import historical_role


@pytest.mark.parametrize(("flags", "minutes", "expected"), [
    ({("starting_lineup", "Centre-Back")}, 80, "Centre-Back"),
    ({("substitutes", "Centre-Back")}, 20, None),
    ({("substitutes", "Centre-Back")}, None, None),
    ({("starting_lineup", "Centre-Back")}, None, None),
    ({("starting_lineup", "Centre-Back"), ("starting_lineup", "Left-Back")}, 90, None),
    ({("starting_lineup", "Centre-Back"), ("starting_lineup", "Centre-Back")}, 90, "Centre-Back"),
])
def test_start_evidence_normalizes_duplicates_and_ignores_substitutes(flags, minutes, expected):
    assert recorded_start(flags, minutes) == expected


def test_club_is_part_of_the_exact_observation_key():
    assert len({key("100", "1", "5"), key("101", "1", "5"), key("100", "1", "6")}) == 3


def test_scope_uses_season_and_domestic_competition_codes():
    assert in_scope({"season":"2024","competition_id":"GB1"})
    assert not in_scope({"season":"2025","competition_id":"GB1"})
    assert not in_scope({"season":"2024","competition_id":"CL"})


def test_position_threshold_and_conflict_handling():
    positions = Counter({"Centre-Back": 10, "Left-Back": 3, "Mystery": 1})
    assert profile_evidence(positions, 0) == ("recorded_starts", "cb", ["cb", "fb"])
    assert profile_evidence(positions, 1) == ("conflicting", None, [])
    assert profile_evidence(Counter({"Defender": 10}), 0) == ("insufficient", None, [])
    assert profile_evidence(Counter({"Goalkeeper": 9, "Centre-Back": 1}), 0) == ("conflicting", None, [])
    assert profile_evidence(Counter({"Centre-Back": 3}), 0) == ("insufficient", None, [])
    tied = Counter({"Centre-Forward": 6, "Right Winger": 6})
    assert profile_evidence(tied, 0, preferred="st") == ("recorded_starts", "st", ["st", "wing"])


def test_established_secondary_role_qualifies_and_rejects_unsupported_role():
    profile = SimpleNamespace(position="defender", minutes=950, metric_observations={})
    role = historical_role(profile, {"confidence":"recorded_starts", "compatible":["cb","fb"],
                                    "primary_family":"fb", "starts":{"Centre-Back":5,"Left-Back":10}})
    assert assess_compatibility("cb", role).status == "verified_versatile"
    assert assess_compatibility("gk", role).status == "incompatible"
    assert not assess_compatibility("cm", role).eligible


def test_missing_identity_leaves_inference_provenance_explicit():
    profile = SimpleNamespace(position="defender", minutes=950, metric_observations={})
    role = historical_role(profile, {"confidence":"missing"})
    assert role.basis == "broad_fallback"
    assert "Statistical fallback" in role.explanation

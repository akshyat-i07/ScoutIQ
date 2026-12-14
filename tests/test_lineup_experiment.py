from types import SimpleNamespace

import pytest

from scoutiq_api.analysis_roles import assess_compatibility
from scoutiq_api.analysis_roles import resolve_role
from scoutiq_api.position_evidence import summarize_positions
from scripts.audit_lineup_source import in_scope, key, recorded_start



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
    assert summarize_positions({"Defender": 10}).confidence == "insufficient"
    assert summarize_positions({"Goalkeeper": 9, "Centre-Back": 1}).confidence == "conflicting"
    tied = summarize_positions({"Centre-Forward": 6, "Right Winger": 6}, "st")
    assert tied.primary_family == "st"
    assert tied.families == {"st": 6, "wing": 6}


def test_established_secondary_role_qualifies_and_rejects_unsupported_role():
    profile = SimpleNamespace(position="defender", minutes=950, metric_observations={})
    role = resolve_role(profile, {"Centre-Back":5,"Left-Back":10})
    assert assess_compatibility("cb", role).status == "verified_versatile"
    assert assess_compatibility("gk", role).status == "incompatible"
    assert not assess_compatibility("cm", role).eligible


def test_missing_identity_leaves_inference_provenance_explicit():
    profile = SimpleNamespace(position="defender", minutes=950, metric_observations={})
    role = resolve_role(profile, {})
    assert role.basis == "broad_fallback"
    assert role.position_evidence.confidence == "missing"


def test_split_experience_keeps_multiple_families_without_blanket_relaxation():
    split = summarize_positions({"Central Midfield":4,"Defensive Midfield":4,"Right-Back":2}, "cdm")
    assert split.primary_family == "cdm"
    assert split.families == {"cm":4,"cdm":4}
    assert not next(row for row in split.distribution if row.position=="Right-Back").established
    assert summarize_positions({"Central Midfield":4,"Right-Back":2}).primary_family is None

from datetime import date
from decimal import Decimal

import pytest

from scoutiq_db.seed import fixture_tables
from scoutiq_ingest.matching import rapidfuzz_score
from scoutiq_ingest.preprocess import prepare


def test_typed_statistics_preserve_null_zero_and_use_minutes():
    _, profiles, _, _ = prepare(fixture_tables(), rapidfuzz_score)
    first, second, *_ = profiles
    assert first["position_group"] == "midfielder"
    assert first["nationality"] == "ESP"
    assert first["goals"] == 0
    assert first["assists_per90"] == Decimal("0.2")
    assert first["expected_goals"] == Decimal("1.5")
    assert second["assists"] is None
    assert second["assists_per90"] is None
    assert (first["valuation_date"], first["valuation_eur"]) == (date(2025, 5, 30), 17_000_000)


def test_missing_and_zero_minutes_make_rates_unavailable():
    tables = fixture_tables()
    tables["stats"][0]["Min"] = "N/A"
    tables["stats"][1]["Min"] = "0"
    _, profiles, _, _ = prepare(tables, rapidfuzz_score)
    assert [row["minutes"] for row in profiles[:2]] == [None, 0]
    assert all(row["goals_per90"] is None for row in profiles[:2])


def test_duplicate_rows_and_conflicting_club_stint():
    tables = fixture_tables()
    tables["stats"].append({**tables["stats"][0], "Rk": "90"})
    _, profiles, _, removed = prepare(tables, rapidfuzz_score)
    assert len(profiles) == 7
    assert removed == {"stats": 1}
    tables["stats"][-1]["Min"] = "10"
    with pytest.raises(ValueError, match="Conflicting club-season"):
        prepare(tables, rapidfuzz_score)


def test_verified_club_alias_and_manual_review():
    tables = fixture_tables()
    tables["stats"][2]["Squad"] = "Fiction Football Club"
    aliases = {"Fiction Football Club": "10"}
    _, profiles, suggestions, _ = prepare(tables, rapidfuzz_score, club_aliases=aliases)
    assert profiles[2]["identity_status"] == "review"
    assert suggestions[0]["candidate_id"] == "2"
    _, profiles, _, _ = prepare(
        tables, rapidfuzz_score, club_aliases=aliases,
        reviewed={("bea inventd", "2001", "10"): "2"},
    )
    assert profiles[2]["identity_status"] == "manual"
    assert profiles[2]["Squad"] == "Fiction FC"
    assert profiles[2]["valuation_status"] == "missing"
    with pytest.raises(ValueError, match="conflicts with verified"):
        prepare(tables, rapidfuzz_score, club_aliases=aliases,
                reviewed={("bea inventd", "2001", "10"): "5"})


def test_nonfinite_and_fractional_count_rejected():
    tables = fixture_tables()
    tables["stats"][0]["xG"] = "Infinity"
    with pytest.raises(ValueError, match="xG"):
        prepare(tables, rapidfuzz_score)
    tables["stats"][0]["xG"] = "1.0"
    tables["stats"][0]["Gls"] = "1.5"
    with pytest.raises(ValueError, match="Gls"):
        prepare(tables, rapidfuzz_score)


def test_duplicate_valuation_and_invalid_date():
    tables = fixture_tables()
    tables["valuations"].append(dict(tables["valuations"][0]))
    _, profiles, _, removed = prepare(tables, rapidfuzz_score)
    assert removed == {"valuations": 1}
    assert profiles[0]["valuation_eur"] == 17_000_000
    tables["valuations"][-1]["date"] = "2025-02-30"
    with pytest.raises(ValueError, match="day is out of range"):
        prepare(tables, rapidfuzz_score)

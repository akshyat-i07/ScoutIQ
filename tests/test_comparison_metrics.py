from decimal import Decimal

from scoutiq_ingest.backfill_metrics import position_observations
from scoutiq_ingest.metrics import METRICS, SOURCE_COLUMNS, TEMPLATES, midrank


def test_verified_metric_bindings_preserve_missing_and_zero():
    raw = position_observations({
        "G-PK": "4", "Sh": "20", "SoT": "8", "npxG": "5.5",
        "Ast": "0", "PSxG+/-": "-1.5", "Cmp": "15", "Att": "20", "GA": "",
    })
    assert "GA" not in raw
    assert raw["Ast"] == 0
    assert METRICS["npg"].value(raw, 180) == 2
    assert METRICS["conversion"].value(raw, 180) == 20
    assert METRICS["sot"].value(raw, 180) == 40
    assert METRICS["pass_pct"].value(raw, 180) == 75
    assert METRICS["finishing"].value(raw, 180) == Decimal("-0.75")
    assert METRICS["psxg"].value(raw, 180) == Decimal("-0.75")
    assert METRICS["assists"].value(raw, 180) == 0
    assert METRICS["conceded"].value(raw, 180) is None
    assert METRICS["npg"].value(raw, 0) is None
    assert METRICS["conversion"].value({**raw, "Sh": 0}, 180) is None


def test_templates_and_empirical_midrank():
    assert len(TEMPLATES) == 8
    assert all(set(metrics.split()) <= METRICS.keys() for _, _, metrics in TEMPLATES.values())
    assert {"G-PK", "Sh", "Cmp_stats_keeper_adv"} <= SOURCE_COLUMNS
    reference = [Decimal(x) for x in (1, 1, 2, 3, 4)]
    assert midrank(Decimal(1), reference, "higher") == 20
    assert midrank(Decimal(1), reference, "lower") == 80
    assert midrank(Decimal(5), reference, "higher") == 100
    assert midrank(Decimal(0), reference, "higher") == 0

"""Recruitment scoring and persisted historical constraints."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from scoutiq_api.recruitment import ATTRIBUTES, TEMPLATES, calculate_score, metric_percentile, normalized_weights, observed_values
from scoutiq_db.models import Competition, LineupStart, Player, PlayerSeasonStats, Season
from scoutiq_ingest.metrics import METRICS, midrank
from test_api import client  # noqa: F401
from test_phase1b_database import migrated_db  # noqa: F401

PATH = "/api/v1/recruitment/search"
BASE = {"position":"cm","priorities":{"Creativity":4,"Possession retention":2},"season":"2024-25",
        "valuation_as_of":"2025-05-30"}


def test_all_position_attributes_use_unique_registered_metrics():
    assert set(ATTRIBUTES) == set(TEMPLATES)
    for attrs in ATTRIBUTES.values():
        keys = [key for metrics in attrs.values() for key in metrics]
        assert len(keys) == len(set(keys))
        assert set(keys) <= METRICS.keys()


def test_weighted_scores_midrank_and_missing_metric_policy():
    metrics = {"Creation": ("keys",), "Retention": ("dispossessed",)}
    cohort = [Decimal(n) for n in [0,1,1,2,3]]
    refs = dict(keys=cohort, dispossessed=cohort)
    observed = {"keys":Decimal(2),"dispossessed":Decimal(0)}
    assert metric_percentile(Decimal(1),cohort,"higher") == float(midrank(Decimal(1),cohort,"higher")) == 40
    assert metric_percentile(Decimal(0),cohort,"lower") == 90
    low = normalized_weights({"Creation":3,"Retention":1,"Ignored":0})
    high = normalized_weights({"Creation":3,"Retention":4})
    assert sum(low.values()) == pytest.approx(1)
    for weights in (low, high):
        score, attributes = calculate_score(observed, refs, metrics, weights)
        assert score == pytest.approx(70 * weights["Creation"] + 90 * weights["Retention"])
        assert [a.metrics[0].value for a in attributes] == [2,0]
    assert calculate_score({"keys":Decimal(2)},refs,metrics,low) is None
    assert calculate_score(observed,refs,metrics,high)[0] > calculate_score(observed,refs,metrics,low)[0]
    profile = SimpleNamespace(metric_observations={"Cmp":49,"Att":50,"Dis":0},minutes=900)
    assert observed_values(profile,["pass_pct","dispossessed"]) == {"dispossessed":Decimal(0)}


@pytest.mark.parametrize("override",[
    {"position":"left-back"}, {"priorities":{"Unknown":1}}, {"priorities":{"Creativity":0}},
    {"priorities":{"Creativity":5}}, {"priorities":{"Creativity":True}}, {"priorities":{"Creativity":1.5}},
    {"min_age":30,"max_age":21}, {"min_value_eur":5,"max_value_eur":1},
    {"competition_ids":[1,1]}, {"competition_ids":[]}, {"season":"1990-91"}, {"limit":26},
    {"position":"gk"}, {"min_minutes":0}, {"unexpected_key":1},
])
def test_invalid_payloads(client, override):
    assert client.post(PATH,json={**BASE,**override}).status_code == 422


def test_options_and_insufficient_cohort(client):
    options = client.get("/api/v1/recruitment/options").json()
    assert set(options["positions"]) == set(ATTRIBUTES)
    assert "2024-25" in options["seasons"]
    result = client.post(PATH,json=BASE).json()
    assert result["empty_reason"] and not result["recommendations"]


@pytest.fixture
def populated(client, migrated_db):
    connection,_,_ = migrated_db
    with Session(bind=connection, join_transaction_mode="create_savepoint") as db:
        ana = db.scalar(select(Player).where(Player.display_name == "Ana Ficción"))
        original = list(db.scalars(select(PlayerSeasonStats).where(PlayerSeasonStats.player_id==ana.id)))
        parent = original[0]
        league = Competition(code="fixture-league",name="Additional fixture league")
        db.add(league)
        db.flush()
        season = Season(competition_id=league.id,label="2024-25",starts_on=date(2024,8,1),ends_on=date(2025,5,30))
        db.add(season)
        db.flush()

        def add_starts(stats, position, count, offset=0):
            db.add_all(LineupStart(profile_id=stats.id,external_game_id=i+1+offset,match_date=date(2025,4,2),
                                  position=position,match_minutes=90,source_digest="a"*64) for i in range(count))

        for stats in original:
            stats.minutes = 1000
            stats.position = "midfielder"
            stats.metric_observations = {"KP":23,"Dis":0,"xAG":4}
            add_starts(stats,"Attacking Midfield",7)
            add_starts(stats,"Central Midfield",3,7)
        for index in range(8):
            player = Player(display_name=f"Recruit fixture {index}",birth_year=2000,nationality="ENG")
            db.add(player)
            db.flush()
            stats = PlayerSeasonStats(provider_id=parent.provider_id, import_id=parent.import_id,player_id=player.id,
                                      club_id=parent.club_id,season_id=season.id,position="goalkeeper" if index==7 else "midfielder",
                                      minutes=1200,metric_observations={"KP":index,"Dis":12-index,
                                        **({"xAG":index} if index!=0 else {})})
            db.add(stats)
            db.flush()
            add_starts(stats,"Goalkeeper" if index==7 else "Central Midfield",6)
        db.commit()
        return client, ana.id, league.id


def test_position_budget_club_nationality_age_and_cohort_invariance(populated):
    http, identity, alternate = populated
    unrestricted = http.post(PATH,json=BASE).json()
    assert unrestricted["cohort_size"] == 9
    assert unrestricted["incomplete_count"] == 1
    recs = unrestricted["recommendations"]
    assert len(recs) == len({r["profile"]["player"]["id"] for r in recs}) == 7
    assert all(r["profile"]["position"] != "goalkeeper" for r in recs)
    assert any(r["compatibility"]["status"] == "verified_direct" for r in recs)
    ana = next(r["profile"] for r in recs if r["profile"]["player"]["id"]==identity)
    league, club = ana["competition_id"], ana["club_id"]
    criteria = {**BASE,"max_age":ana["approximate_age"],"nationality":"ESP","club_id":club,"max_value_eur":17_000_000,
                "competition_ids":[league,alternate],"min_minutes":950}
    result = http.post(PATH,json=criteria).json()
    assert result["cohort_size"] == unrestricted["cohort_size"]
    row, = result["recommendations"]
    assert row["profile"]["player"]["id"] == identity
    assert row["profile"]["club_id"] == club and row["profile"]["approximate_age"] == ana["approximate_age"]
    assert row["compatibility"]["status"] == "verified_versatile"
    assert row["profile"]["eligible_valuation"] == {"amount_eur":17_000_000,"observed_on":"2025-05-30"}
    assert http.post(PATH,json=criteria).json() == result
    for filter_change in ({"max_age":5},{"max_value_eur":1},{"valuation_as_of":"2025-05-29"},
                          {"valuation_as_of":"2026-01-01"},{"nationality":"FRA"},{"club_id":999999},
                          {"min_minutes":1100}):
        empty=http.post(PATH,json={**criteria,**filter_change}).json()
        assert empty["empty_reason"] and not empty["recommendations"]

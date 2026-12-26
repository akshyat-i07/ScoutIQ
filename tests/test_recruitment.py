"""Recruitment scoring and persisted historical constraints."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from scoutiq_api.recruitment import ATTRIBUTES, TEMPLATES, calculate_score, exclusion_reasons, metric_percentile, normalized_weights, observed_values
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


def test_full_population_pagination_name_filter_and_analysis(populated):
    http, identity, _ = populated
    whole = http.post(PATH, json=BASE).json()
    first = http.post(PATH, json={**BASE, "limit":2}).json()
    second = http.post(PATH, json={**BASE, "limit":2, "offset":2}).json()
    assert whole["total_ranked"] == first["total_ranked"] == second["total_ranked"] == 7
    assert first["recommendations"] + second["recommendations"] == whole["recommendations"][:4]
    found = http.post(PATH, json={**BASE, "player_query":"ana ficcion", "include_analysis":True}).json()
    candidate, = found["recommendations"]
    expected = next(r for r in whole["recommendations"] if r["profile"]["player"]["id"] == identity)
    assert found["matching_ranked"] == 1
    assert found["cohort_size"] == whole["cohort_size"]
    assert candidate["analysis"]["template"] == "Central midfielder"
    assert any(item["values"][0]["percentile"] is None for item in candidate["analysis"]["metrics"])
    assert next(item for item in candidate["analysis"]["metrics"] if item["id"] == "dispossessed")["values"][0]["value"] == 0
    assert {**candidate, "analysis":None} == expected
    missing = http.post(PATH, json={**BASE,"player_query":"Recruit fixture 0"}).json()
    assert missing["matching_ranked"] == 0
    assert missing["exclusions"] == {"missing":1, "exposure":0, "both":0}
    assert missing["unscored_matches"][0]["reasons"] == {"Creativity":["missing"]}


@pytest.mark.parametrize("sort,descending", [("attribute_asc", False), ("attribute_desc", True),
                                             ("score_asc", False), ("name_desc", True)])
def test_result_sort_across_pages_preserves_recruitment_ranks(populated, sort, descending):
    http, _, _ = populated
    ranked = http.post(PATH, json=BASE).json()["recommendations"]
    request = {**BASE, "sort": sort, "limit": 2}
    if sort.startswith("attribute"):
        request["sort_attribute"] = "Creativity"
    actual = []
    for offset in range(0, len(ranked), 2):
        response = http.post(PATH, json={**request, "offset": offset})
        assert response.status_code == 200
        actual.extend(response.json()["recommendations"])
    if sort.startswith("attribute"):
        key = lambda row: next(attribute["score"] for attribute in row["attributes"] if attribute["name"] == "Creativity")
    elif sort == "name_desc":
        key = lambda row: row["profile"]["player"]["display_name"].lower()
    else:
        key = lambda row: row["score"]
    assert actual == sorted(ranked, key=key, reverse=descending)


def test_goalscoring_output_reuses_non_penalty_goal_rate(client):
    response = client.get("/api/v1/recruitment/options").json()
    output = next(a for a in response["positions"]["st"]["attributes"] if a["name"] == "Goalscoring output")
    assert output["metrics"][0]["formula"] == "G-PK × 90 / Min"
    finishing = next(a for a in response["positions"]["st"]["attributes"] if a["name"] == "Finishing")
    assert finishing["label"] == "Finishing overperformance"
    metrics = SimpleNamespace(metric_observations={"G-PK":5, "npxG":3}, minutes=900)
    assert observed_values(metrics, ["npg","finishing"]) == {"npg":Decimal(".5"),"finishing":Decimal(".2")}


def test_zero_attempts_are_exposure_not_missing():
    profile = SimpleNamespace(metric_observations={"Cmp":0, "Att":0}, minutes=900)
    attrs = {"Passing quality":("pass_pct",), "Possession retention":("dispossessed",)}
    assert exclusion_reasons(profile, attrs, dict.fromkeys(attrs, .5), {}) == {
        "Passing quality":["exposure"], "Possession retention":["missing"]}

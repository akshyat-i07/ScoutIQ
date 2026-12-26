from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from scoutiq_api.main import ASSETS, app, get_session
from scoutiq_db.seed import seed
from test_phase1b_database import migrated_db  # noqa: F401


@pytest.fixture
def client(migrated_db):  # noqa: F811
    connection, _, _ = migrated_db
    seed(connection)

    def sessions():
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session

    app.dependency_overrides[get_session] = sessions
    try:
        yield TestClient(app, base_url="http://localhost")
    finally:
        app.dependency_overrides.pop(get_session)


def test_health_and_player_filters(client):
    assert client.get("/health").json() == {"status": "ok"}
    result = client.get("/api/v1/players", params={
        "q": "FICCIÓN", "position": "midfielder", "nationality": "esp", "min_minutes": 500,
    })
    assert result.status_code == 200, result.text
    assert result.json()["total"] == 1
    row = result.json()["results"][0]
    assert row["goals"] == 0
    assert row["assists_per90"] == 0.2
    assert row["season"] == "2024-25"
    assert client.get("/api/v1/players", params={"q": "%"}).json()["total"] == 0
    page = client.get("/api/v1/players?sort=minutes&limit=2&offset=1").json()
    assert page["total"] == 7
    assert len(page["results"]) == 2


def test_profile_comparison_and_valuation_cutoff(client):
    listed = client.get("/api/v1/players?q=Ana").json()["results"]
    player_id = listed[0]["player"]["id"]
    player = client.get(f"/api/v1/players/{player_id}").json()
    assert len(player["performances"]) == 2
    assert {row["assists"] for row in player["performances"]} == {4, None}
    ids = [row["profile_id"] for row in player["performances"]]
    comparison = client.get("/api/v1/comparisons", params=[("profile_id", item) for item in reversed(ids)])
    assert comparison.status_code == 200
    assert [row["profile_id"] for row in comparison.json()] == ids[::-1]
    history = client.get(f"/api/v1/players/{player_id}/valuations?as_of=2025-05-30").json()
    assert [row["amount_eur"] for row in history["observations"]] == [17_000_000]
    assert len(client.get(f"/api/v1/players/{player_id}/valuations").json()["observations"]) == 2


def test_budget_filter_and_invalid_requests(client):
    base = "/api/v1/players"
    params = {"max_value_eur": 17_000_000, "valuation_provider": "synthetic-values",
              "valuation_as_of": "2025-05-30"}
    assert client.get(base, params=params).json()["total"] == 2
    assert client.get(base, params={**params, "valuation_as_of": "2025-05-29"}).json()["total"] == 0
    assert client.get(base, params={"max_value_eur": 100}).status_code == 422
    assert client.get(base, params={"min_birth_year": 2020, "max_birth_year": 2000}).status_code == 422
    assert client.get(base, params={"limit": 101}).status_code == 422
    assert client.get(base + "/9999").status_code == 404
    assert client.get("/api/v1/comparisons?profile_id=1&profile_id=1").status_code == 422


def test_valuation_ranges_and_sort_are_applied_before_paging(client):
    path = "/api/v1/players"
    scope = {"valuation_provider": "synthetic-values", "valuation_as_of": "2025-05-30"}
    exact = {"min_value_eur": 17_000_000, "max_value_eur": 17_000_000}
    seen = []
    for offset in (0, 1):
        response = client.get(path, params={**scope, **exact, "sort": "value_desc", "limit": 1, "offset": offset})
        assert response.status_code == 200, response.text
        page = response.json()
        assert page["total"] == 2
        row, = page["results"]
        assert row["eligible_valuation"] == {"amount_eur": 17_000_000, "observed_on": "2025-05-30"}
        seen.append(row["profile_id"])
    assert seen[0] < seen[1]
    assert client.get(path, params={**scope, "sort": "value_asc"}).json()["total"] == 2
    assert client.get(path, params={**scope, "min_value_eur": 18_000_000}).json()["total"] == 0
    assert client.get(path, params={**scope, **exact, "valuation_as_of": "2025-06-03"}).json()["total"] == 0
    assert client.get(path, params={**scope, **exact, "min_value_eur": 18_000_000}).status_code == 422
    assert client.get(path, params={"sort": "value_asc"}).status_code == 422
    assert client.get(path, params={"valuation_as_of": "2025-05-30"}).status_code == 422
    assert client.get(path, params={**scope, "position": "midfielder", "min_minutes": 500}).json()["total"] == 1
    rows = client.get(path, params={"sort": "age"}).json()["results"]
    ages = [row["approximate_age"] for row in rows]
    assert ages == sorted(ages, key=lambda age: (age is None, age))


def test_age_filters_use_the_profile_season_end_year(client):
    path = "/api/v1/players"
    rows = client.get(path).json()["results"]
    observed = [row for row in rows if row["player"]["birth_year"] is not None]
    assert all(row["approximate_age"] == 2025 - row["player"]["birth_year"] for row in observed)
    assert any(row["approximate_age"] is None for row in rows)
    age = observed[0]["approximate_age"]
    expected = {row["profile_id"] for row in observed if row["approximate_age"] == age}
    filtered = client.get(path, params={"min_age": age, "max_age": age}).json()["results"]
    assert {row["profile_id"] for row in filtered} == expected
    assert client.get(path, params={"min_age": 30, "max_age": 20}).status_code == 422


def test_dataset_metadata_resolves_only_available_providers(client, monkeypatch):
    monkeypatch.delenv("SCOUTIQ_VALUATION_PROVIDER", raising=False)
    metadata = client.get("/api/v1/dataset").json()
    assert metadata["valuation_provider"] == "synthetic-values"
    assert metadata["valuation_as_of"] == "2025-05-30"
    assert len(metadata["comparison_templates"]) == 8
    assert metadata["comparison_min_minutes"] == 900
    monkeypatch.setenv("SCOUTIQ_VALUATION_PROVIDER", "missing")
    assert client.get("/api/v1/dataset").json()["valuation_provider"] is None


def test_advanced_comparison_keeps_missing_metrics_and_validates_scope(client):
    profiles = client.get("/api/v1/players?q=Ana").json()["results"]
    params = [("profile_id", row["profile_id"]) for row in profiles]
    response = client.get("/api/v1/comparisons/metrics", params=params + [("template", "cm")])
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["minimum_minutes"] == 900
    assert data["position"] == "midfielder"
    assert len(data["metrics"]) == 9
    assert all(not metric["radar"] and all(v["value"] is None and v["percentile"] is None
                                          for v in metric["values"]) for metric in data["metrics"])
    single = client.get("/api/v1/comparisons/metrics", params=params[:1] + [("template", "cm")])
    assert single.status_code == 200, single.text
    assert single.json()["reference_count"] == data["reference_count"]
    assert [metric["values"] for metric in single.json()["metrics"]] == [
        metric["values"][:1] for metric in data["metrics"]
    ]
    assert client.get("/api/v1/comparisons", params=params[:1]).status_code == 422
    assert client.get("/api/v1/comparisons/metrics", params=params + [("template", "bad")]).status_code == 422
    assert client.get("/api/v1/comparisons/metrics", params=params + [
        ("template", "cm"), ("competition_id", 9999),
    ]).status_code == 422


def test_shortlist_add_and_remove_are_idempotent(client):
    row = client.get("/api/v1/players?limit=1").json()["results"][0]
    player_id = row["player"]["id"]
    url = f"/api/v1/shortlist/{player_id}"
    assert client.put(url).status_code == 204
    assert client.put(url).status_code == 204
    entries = client.get("/api/v1/shortlist").json()
    assert [entry["player"]["id"] for entry in entries] == [player_id]
    assert client.delete(url).status_code == 204
    assert client.delete(url).status_code == 204
    assert client.get("/api/v1/shortlist").json() == []


def test_openapi_contract_is_local():
    client = TestClient(app, base_url="http://localhost")
    schema = client.get("/openapi.json").json()
    assert "/api/v1/players" in schema["paths"]
    assert "/api/v1/similarity" in schema["paths"]
    assert "/api/v1/shortlist/{player_id}" in schema["paths"]
    assert TestClient(app).get("/openapi.json").status_code == 400


def test_similarity_request_validation_and_low_minutes(client):
    row = client.get("/api/v1/players?q=Ana&position=midfielder").json()["results"][0]
    path = "/api/v1/similarity"
    filters = {"profile_id": row["profile_id"], "min_minutes": 5000}
    response = client.get(path, params=filters)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "insufficient_data"
    assert response.json()["recommendations"] == []
    assert client.get(path, params={**filters, "profile_id": 9999}).status_code == 404
    assert client.get(path, params={**filters, "template": "gk"}).status_code == 422
    assert client.get(path, params={**filters, "min_age": 35, "max_age": 18}).status_code == 422
    assert client.get(path, params={**filters, "min_value_eur": 5_000_000, "max_value_eur": 100_000}).status_code == 422


def test_similarity_scope_and_role_are_resolved_automatically(client):
    row = client.get("/api/v1/players?q=Ana&position=midfielder").json()["results"][0]
    path = "/api/v1/similarity"
    role = client.get(path + "/role", params={"profile_id": row["profile_id"]}).json()
    assert (role["template"], role["basis"]) == ("cm", "broad_fallback")
    params = {"profile_id": row["profile_id"], "competition_ids": [row["competition_id"]], "min_minutes": 5000}
    result = client.get(path, params=params)
    assert result.status_code == 200, result.text
    assert result.json()["candidate_leagues"] == [row["competition"]]
    assert result.json()["analysis_role"] == role
    assert result.json()["ranking_mode"] == "pure"
    balanced = client.get(path, params={**params, "ranking_mode": "balanced"}).json()
    assert balanced["ranking_weights"] == [0.7, 0.2, 0.1]
    assert balanced["candidate_leagues"] == result.json()["candidate_leagues"]
    assert client.get(path, params={**params, "ranking_mode": "invalid"}).status_code == 422
    assert client.get(path, params={**params, "competition_ids": [2147483647]}).status_code == 422


def test_lineup_import_and_supported_similarity_override(client, migrated_db):
    from datetime import date
    from scripts.import_lineup_starts import merge_starts

    connection, _, _ = migrated_db
    row = client.get("/api/v1/players?q=Ana&position=midfielder").json()["results"][0]
    records = [
        {"profile_id": row["profile_id"], "external_game_id": game, "match_date": date(2025, 5, 1),
         "position": "Central Midfield" if game < 6 else "Defensive Midfield",
         "match_minutes": 80, "source_digest": "a" * 64}
        for game in range(1,9)
    ]
    with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
        assert merge_starts(session, records) == 8
        assert merge_starts(session, records) == 0
        session.commit()
    path = "/api/v1/similarity"
    params = {"profile_id": row["profile_id"]}
    role = client.get(path+"/role", params=params).json()
    assert role["template"] == "cm"
    assert role["position_evidence"]["families"] == {"cm":5,"cdm":3}
    response = client.get(path, params={**params,"template":"cdm","min_minutes":5000})
    assert response.status_code == 200
    assert response.json()["analysis_role"]["template"] == "cdm"
    assert client.get(path, params={**params,"template":"fb"}).status_code == 422



@pytest.mark.skipif(not (ASSETS / "swagger-ui-bundle.js").is_file(), reason="optional local Swagger assets not installed")
def test_swagger_serves_assets_locally():
    client = TestClient(app, base_url="http://localhost")
    response = client.get("/docs")
    assert response.status_code == 200
    assert "/swagger-assets/swagger-ui-bundle.js" in response.text
    assert "cdn.jsdelivr" not in response.text
    assert client.get("/swagger-assets/swagger-ui-bundle.js").status_code == 200


def test_method_discovery_and_rejection():
    client = TestClient(app, base_url="http://localhost")
    for path, expected in (
        ("/api/v1/players", {"GET", "HEAD", "OPTIONS"}),
        ("/api/v1/shortlist/1", {"PUT", "DELETE", "OPTIONS"}),
    ):
        options = client.options(path)
        assert options.status_code == 204
        assert options.content == b""
        assert set(options.headers["allow"].split(", ")) == expected
        for method in ("POST", "PATCH"):
            response = client.request(method, path)
            assert response.status_code == 405
            assert set(response.headers["allow"].split(", ")) == expected
    assert client.options("/api/v1/unknown").status_code == 404


def test_head_matches_get_headers_without_a_body(client):
    path = "/api/v1/players?limit=1"
    get = client.get(path)
    head = client.head(path)
    assert head.status_code == get.status_code == 200
    assert head.content == b""
    assert head.headers["content-type"] == get.headers["content-type"]
    assert head.headers["content-length"] == get.headers["content-length"]

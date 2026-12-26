"""Mock Gemini and exercise the same recruitment endpoint used by the browser."""
import json
import os
from contextlib import nullcontext
from types import SimpleNamespace

import httpx2
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from google import genai
from google.genai import errors

from scoutiq_api import ai_recruitment as assistant, gemini
import scoutiq_api.main as backend
from scoutiq_api.main import app, get_session
from scoutiq_api.recruitment import ATTRIBUTES, RecruitmentRequest
from test_api import client  # noqa: F401
from test_phase1b_database import migrated_db  # noqa: F401
from test_recruitment import populated  # noqa: F401

URL = "/api/v1/ai/recruitment/search"


@pytest.mark.parametrize("key", ["fixture-persistent-key", "REPLACE_WITH_GEMINI_API_KEY", None])
def test_startup_loads_only_root_env_without_overwriting_process_settings(
    monkeypatch, tmp_path, caplog, key,
):
    project = tmp_path / "project"
    project.mkdir()
    (tmp_path / ".env").write_text("GEMINI_API_KEY=wrong-directory-key\n", encoding="utf-8")
    (project / ".env.example").write_text("GEMINI_API_KEY=template-key\n", encoding="utf-8")
    if key is not None:
        (project / ".env").write_text(
            f"GEMINI_API_KEY={key}\nSCOUTIQ_DATABASE_URL=dotenv-url\nGEMINI_MODEL=dotenv-model\n",
            encoding="utf-8-sig",
        )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(backend, "PROJECT_ROOT", project)
    for setting in ("GEMINI_API_KEY", "GEMINI_MODEL", "SCOUTIQ_DATABASE_URL"):
        monkeypatch.setenv(setting, "fixture")
        monkeypatch.delenv(setting, raising=False)
    monkeypatch.setenv("SCOUTIQ_DATABASE_URL", "launcher-url")
    monkeypatch.setattr(backend, "database_engine", lambda: SimpleNamespace(dispose=lambda: None))
    caplog.set_level("INFO", logger="uvicorn.error")
    with TestClient(app, base_url="http://localhost") as http:
        if key == "fixture-persistent-key":
            assert gemini.api_key() == key
            assert "Gemini API key configured: yes" in caplog.text
            assert "fixture-persistent-key" not in caplog.text
        else:
            assert http.post(URL, json={"message": "Find a striker"}).status_code == 503
            assert "Gemini API key configured: no" in caplog.text
        assert os.environ["SCOUTIQ_DATABASE_URL"] == "launcher-url"
        if key is not None:
            assert os.environ["GEMINI_MODEL"] == "dotenv-model"


def wire(patch=None, **overrides):
    return json.dumps({
        "status": "ready", "patch": patch or {}, "summary": "Historical recruitment.",
        "questions": [], "unsupported": [], "ambiguous": [], "assumptions": [], "proxies": [],
        **overrides,
    })


@pytest.fixture
def isolated_api():
    app.dependency_overrides[get_session] = lambda: None
    try:
        yield TestClient(app, base_url="http://localhost")
    finally:
        app.dependency_overrides.pop(get_session)


@pytest.mark.parametrize("position", ATTRIBUTES)
def test_default_priorities_are_supported_and_balanced(position):
    state, notes = assistant.merge(None, assistant.BriefPatch(position=position))
    assert set(state.priorities) <= ATTRIBUTES[position].keys()
    assert list(state.priorities.values()) == [2, 2]
    assert notes


@pytest.mark.parametrize("position", ATTRIBUTES)
def test_all_positions_automatically_execute_valid_briefs(monkeypatch, client, position):
    priority = next(iter(ATTRIBUTES[position]))
    monkeypatch.setattr(gemini, "generate", lambda *args: wire({
        "position": position, "priorities": [{"name": priority, "priority": 3}],
    }))
    reply = client.post(URL, json={"message": f"Find players at {position} with strong {priority}"})
    assert reply.status_code == 200, reply.text
    result = reply.json()
    assert result["status"] == "completed"
    assert result["state"]["position"] == result["results"]["position"] == position
    assert result["state"]["priorities"] == {priority: 3}
    if not result["results"]["recommendations"]:
        assert result["results"]["empty_reason"]


def test_followups_only_change_explicit_fields():
    state, _ = assistant.merge(None, assistant.BriefPatch(
        position="wing", max_age=22, min_value_eur=20_000_000, max_value_eur=39_999_999,
        min_minutes=1500, priorities=[assistant.AttributeChange(name="Chance creation", priority=4)],
    ))
    revised, _ = assistant.merge(state, assistant.BriefPatch(max_value_eur=50_000_000))
    assert revised.model_dump() == {**state.model_dump(), "max_value_eur": 50_000_000}
    cleared, _ = assistant.merge(revised, assistant.BriefPatch(min_value_eur=None, max_value_eur=None))
    assert cleared.min_value_eur is cleared.max_value_eur is None
    changed, _ = assistant.merge(cleared, assistant.BriefPatch(position="gk"))
    assert changed.priorities == {"Shot stopping": 2, "Distribution": 2}
    assert changed.min_minutes == 1500 and changed.max_age == 22
    still_active = RecruitmentRequest(position="wing", priorities={"Chance creation": 3, "Crossing": 2})
    revised, _ = assistant.merge(still_active, assistant.BriefPatch(
        priorities=[assistant.AttributeChange(name="Crossing", priority=0)],
    ))
    assert revised.priorities == {"Chance creation": 3, "Crossing": 0}


@pytest.mark.parametrize("output, status", [
    ("invalid JSON", 502),
    (wire({"position": "cb", "sql": "DROP TABLE players"}), 502),
    (wire({"position": "cm", "priorities": [{"name": "Creativity", "priority": True}]}), 502),
    (wire({"position": "cm", "priorities": [{"name": "Creativity", "priority": 5}]}), 502),
    (wire({"position": "cm", "valuation_as_of": 1234}), 502),
    (wire({"position": "cm", "priorities": [{"name": "Shot stopping", "priority": 4}]}), 200),
    (wire({"position": "cm", "min_age": 29, "max_age": 24}), 200),
    (wire({"position": "cm", "min_value_eur": 40_000_000, "max_value_eur": 29_999_999}), 200),
    (wire({"position": "cm"}, unsupported=["Injury history is unsupported"]), 200),
    (wire({"position": "wing"}, proxies=["Confirm dispossession avoidance as a partial proxy"]), 200),
    (wire({"position": "cm"}, status="unsupported_request", unsupported=["Live data is unavailable"]), 200),
    (wire({}, status="clarification_required", questions=["Which position?"]), 200),
    (wire({}), 200),
])
def test_unsafe_or_incomplete_output_never_executes(monkeypatch, isolated_api, output, status):
    monkeypatch.setattr(gemini, "generate", lambda *args: output)
    monkeypatch.setattr(assistant, "recruitment_search", lambda *args: pytest.fail("Unexpected recruitment"))
    reply = isolated_api.post(URL, json={"message": "Find a historical midfielder with creative passing."})
    assert reply.status_code == status, reply.text
    if status == 200:
        assert reply.json()["status"] in {"clarification_required", "unsupported_request"}
        assert reply.json()["results"] is None


def test_request_limits_and_prompt_scope(isolated_api):
    previous = RecruitmentRequest(position="wing", priorities={"Chance creation": 4}, competition_ids=[999],
                                  club_id=888, nationality="LOCAL_DATABASE_VALUE", player_query="PRIVATE_PLAYER")
    instruction, contents = assistant.prompt(assistant.AssistantRequest(
        message="Younger than 23", previous=previous, clarification_context=["Look for wingers"],
    ))
    state = json.loads(contents)["previous_requirements"]
    assert state["has_league_filter"] and state["has_club_filter"]
    assert state["position"] == "wing"
    assert all(secret not in contents for secret in ("999", "888", "LOCAL_DATABASE_VALUE", "PRIVATE_PLAYER"))
    assert "Goalscoring output" in instruction and "29999999" in instruction and "max_age 22" in instruction
    assert isolated_api.post(URL, json={"message": "x" * 1501}).status_code == 422
    assert isolated_api.post(URL, json={"message": "Find players", "results": {}}).status_code == 422
    assert isolated_api.post(URL, json={"message": "x" * assistant.MAX_BODY_BYTES}).status_code == 413


def test_provider_schema_keeps_nested_validation_local():
    schema = assistant.provider_schema()
    assert "$defs" not in schema
    assert schema["properties"]["patch"] == {"type": "object", "additionalProperties": True}
    assert "requirements" in schema["required"]
    with pytest.raises(ValueError):
        assistant.Interpretation.model_validate_json(wire({"unknown_filter": True}))


@pytest.mark.parametrize("status,provider_message,code,attempts", [
    (400, "Response schema produces too many states", "schema_rejected", 1),
    (400, "Invalid generation parameter", "invalid_request", 1),
    (400, "API key not valid", "authentication", 1),
    (403, "Restricted", "permission", 1),
    (404, "Model not found", "model_unavailable", 1),
    (429, "Daily quota exhausted", "quota", 1),
    (429, "Too many requests per minute", "rate_limit", 2),
    (503, "Unavailable", "outage", 2),
])
def test_provider_errors_are_classified_and_sanitized(monkeypatch, caplog, isolated_api, status, provider_message, code, attempts):
    secret = "fixture-private-secret"
    monkeypatch.setenv("GEMINI_API_KEY", secret)
    monkeypatch.setenv("GEMINI_MAX_ATTEMPTS", "2")
    monkeypatch.setattr(gemini, "sleep", lambda _seconds: None)
    caplog.set_level("INFO", logger="uvicorn.error")
    calls = []

    def reject(**kwargs):
        calls.append(kwargs)
        raise errors.APIError(status, {"error": {"message": f"{provider_message} https://example.test/?key={secret}"}})

    monkeypatch.setattr(genai, "Client", lambda **kwargs: nullcontext(
        SimpleNamespace(models=SimpleNamespace(generate_content=reject)),
    ))
    reply = isolated_api.post(URL, json={"message": "Private fixture recruitment brief"})
    assert reply.headers["X-ScoutIQ-Error-Code"] == code
    assert len(calls) == attempts
    assert reply.headers["X-ScoutIQ-Request-ID"] in caplog.text
    assert code in caplog.text
    assert secret not in caplog.text + reply.text
    assert "Private fixture recruitment brief" not in caplog.text


def test_missing_key_preserves_manual_recruitment(monkeypatch, isolated_api):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    reply = isolated_api.post(URL, json={"message": "Find a striker"})
    assert reply.status_code == 503
    assert "GEMINI_API_KEY" in reply.json()["detail"]


@pytest.mark.parametrize("failure, expected", [
    (errors.APIError(403, {"message": "secret"}), 503),
    (errors.APIError(404, {"message": "secret"}), 503),
    (errors.APIError(429, {"message": "secret"}), 429),
    (errors.APIError(503, {"message": "secret"}), 503),
    (httpx2.ReadTimeout("secret"), 504),
    (httpx2.ConnectError("secret"), 503),
])
def test_sdk_failure_mapping(monkeypatch, failure, expected):
    def upstream(**kwargs):
        raise failure

    monkeypatch.setenv("GEMINI_API_KEY", "test-placeholder")
    monkeypatch.setattr(genai, "Client", lambda **kwargs: nullcontext(
        SimpleNamespace(models=SimpleNamespace(generate_content=upstream)),
    ))
    with pytest.raises(HTTPException) as caught:
        gemini.generate("instructions", "user text", {})
    assert caught.value.status_code == expected
    assert "secret" not in caught.value.detail


def test_sdk_structured_output_and_transport_options(monkeypatch):
    schema = assistant.Interpretation.model_json_schema()

    def upstream(**kwargs):
        assert kwargs["model"] == "fixture-model"
        assert kwargs["contents"] == "user-only content"
        config = kwargs["config"]
        assert config.response_json_schema is schema or config.response_json_schema == schema
        assert config.response_mime_type == "application/json"
        assert config.automatic_function_calling.disable
        assert not config.tools
        return SimpleNamespace(text=wire({"position": "cm"}))

    def client_factory(**kwargs):
        assert kwargs["http_options"].timeout == 2000
        assert kwargs["http_options"].retry_options.attempts == 1
        return nullcontext(SimpleNamespace(models=SimpleNamespace(generate_content=upstream)))

    monkeypatch.setenv("GEMINI_API_KEY", "test-placeholder")
    monkeypatch.setenv("GEMINI_MODEL", "fixture-model")
    monkeypatch.setenv("GEMINI_TIMEOUT_SECONDS", "2")
    monkeypatch.setattr(genai, "Client", client_factory)
    assert assistant.Interpretation.model_validate_json(gemini.generate("rules", "user-only content", schema)).patch.position == "cm"


def test_automatic_search_matches_manual_and_refines(monkeypatch, populated):
    http, _, league_id = populated
    initial = {"position": "cm", "max_age": 24, "max_value_eur": 29_999_999, "min_minutes": 900,
               "valuation_as_of": "2025-05-30",
               "priorities": [{"name": "Creativity", "priority": 4}]}
    responses = iter([
        wire(initial, requirements=[{"text": "creative central midfielder", "category": "equivalent",
                                    "mandatory": False, "position": "cm", "attribute": "Creativity", "priority": 4}]),
        wire({"max_age": 22, "max_value_eur": None}), wire({"leagues": ["unknown"]}),
        wire({"max_age": 26, "leagues": ["Additional fixture league"]}),
    ])
    monkeypatch.setattr(gemini, "generate", lambda *args: next(responses))
    first = http.post(URL, json={"message": "Creative central midfielder 24 or younger, under €30M."})
    assert first.status_code == 200, first.text
    result = first.json()
    assert result["status"] == "completed"
    manual = http.post("/api/v1/recruitment/search", json=result["state"])
    assert manual.json() == result["results"]
    assert result["state"]["max_age"] == 24
    assert result["state"]["max_value_eur"] == 29_999_999
    follow_up = http.post(URL, json={"message": "Younger than 23, remove the cap", "previous": result["state"]}).json()
    assert follow_up["status"] == "completed"
    assert follow_up["state"] == {**result["state"], "max_age": 22, "max_value_eur": None}
    unknown = http.post(URL, json={"message": "Only the unknown league", "previous": follow_up["state"]}).json()
    assert unknown["status"] == "clarification_required"
    assert unknown["results"] is None
    ranked = http.post(URL, json={"message": "Up to age 26, only the fixture league",
                                 "previous": follow_up["state"]}).json()
    assert ranked["state"]["competition_ids"] == [league_id]
    assert ranked["results"]["recommendations"]
    assert http.post("/api/v1/recruitment/search", json=ranked["state"]).json() == ranked["results"]
    profile = ranked["results"]["recommendations"][0]["profile"]
    monkeypatch.setattr(gemini, "generate", lambda *args: wire({"club": profile["club"], "nationality": "eng"}))
    filtered = http.post(URL, json={"message": f'Only English players from {profile["club"]}',
                                    "previous": ranked["state"]}).json()
    assert filtered["status"] == "completed"
    assert filtered["state"]["club_id"] == profile["club_id"]
    assert filtered["state"]["nationality"] == "ENG"

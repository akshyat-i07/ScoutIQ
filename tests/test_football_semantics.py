"""Evaluate the execution boundary with synthetic interpretations, without paid calls."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scoutiq_api import ai_recruitment as assistant, gemini
from scoutiq_api.recruitment import ATTRIBUTES, RecruitmentRequest
from test_ai_recruitment import wire

CASES = [json.loads(line) for line in Path(__file__).with_name("football_semantic_cases.jsonl").read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("case", CASES, ids=[case["message"] for case in CASES])
def test_football_semantics(case, monkeypatch):
    position = case["position"]
    attribute = case.get("attribute")
    patch = dict(case["patch"], position=position)
    category = case.get("category", "equivalent")
    priority = case["priority"]
    if attribute:
        patch["priorities"] = [{"name": attribute, "priority": priority}]
    if case["message"].startswith("Premier League experienced"):
        patch["priorities"].append({"name": "Interceptions", "priority": 4})
    blocked = case.get("blocked", False)
    requirement = {"text": case["message"], "category": category, "mandatory": blocked,
                   "attribute": attribute, "position": position, "priority": priority if attribute else None,
                   "limitation": "A limited historical observation." if category == "assumed" else None}
    calls = []

    def mocked(instruction, contents, schema):
        payload = json.loads(contents)
        assert payload["message"] == case["message"]
        assert "requirements" in schema["required"]
        assert "football-semantics-v1" in instruction
        assert payload["pending_user_messages"] == case.get("pending", [])
        # An advisory model status must not override typed evidence.
        return wire(patch, status="clarification_required" if category == "proxy" else "ready",
                    requirements=[requirement])

    def execute(requirements, _):
        calls.append(requirements)
        return SimpleNamespace(total_ranked=1)

    previous = None
    if case.get("previous"):
        family = case["previous"]
        previous = RecruitmentRequest(position=family, priorities={next(iter(ATTRIBUTES[family])): 3},
                                      max_age=25, max_value_eur=40_000_000)
    monkeypatch.setattr(gemini, "generate", mocked)
    monkeypatch.setattr(assistant, "resolve_entities", lambda requirements, patch, session: requirements)
    monkeypatch.setattr(assistant, "recruitment_search", execute)
    # This policy test records the engine call. HTTP tests cover the production response model.
    monkeypatch.setattr(assistant, "AssistantResponse", SimpleNamespace)
    result = assistant.assistant_search(assistant.AssistantRequest(
        message=case["message"], previous=previous, clarification_context=case.get("pending", []),
    ), None)
    if blocked:
        assert result.status in {"clarification_required", "unsupported_request"}
        assert not calls
        return
    assert result.status == "completed" and len(calls) == 1
    applied = calls[0]
    assert applied.position == position
    if attribute:
        assert applied.priorities[attribute] == priority
    for name, value in case["patch"].items():
        if name == "age_band":
            field, age = assistant.AGE_DEFAULTS[value]
            assert getattr(applied, field) == age
        elif name != "leagues":
            assert getattr(applied, name) == value
    if previous:
        assert applied.max_value_eur == previous.max_value_eur
    if category in {"unsupported", "proxy", "assumed"}:
        assert result.assumptions


def test_compound_proxy_never_claims_direct_measurement():
    item = assistant.SemanticRequirement(text="physical presence", category="proxy", mandatory=False,
                                         attribute="Aerial ability", blocks=True)
    decision = assistant.decide([item], "cdm", ATTRIBUTES["cdm"])
    assert not decision.questions
    assert "Strength itself is unmeasured" in decision.notes[0]
    assert assistant.decide([item], "gk", ATTRIBUTES["gk"]).questions


def test_direct_filter_explanation_is_not_treated_as_a_scoring_request():
    item = assistant.SemanticRequirement(text="Increase budget to EUR 50M", category="direct",
                                         mandatory=True, attribute="Budget")
    assert not assistant.decide([item], "cm", ATTRIBUTES["cm"]).questions
    assert assistant.decide([item.model_copy(update={"priority": 3})], "cm", ATTRIBUTES["cm"]).questions

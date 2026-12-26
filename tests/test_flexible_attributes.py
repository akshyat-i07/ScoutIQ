import pytest
from pydantic import ValidationError

from scoutiq_api.ai_recruitment import AttributeChange, BriefPatch, merge
from scoutiq_api.recruitment import ATTRIBUTES, EXTENSIONS, RecruitmentRequest, compatible_attributes, normalized_weights


@pytest.mark.parametrize("family", ATTRIBUTES)
def test_compatible_attributes_preserve_role_defaults(family):
    available = compatible_attributes(family)
    assert {name: available[name] for name in ATTRIBUTES[family]} == ATTRIBUTES[family]
    for name in EXTENSIONS[family]:
        assert RecruitmentRequest(position=family, priorities={name: 3}).position == family
    if family == "gk":
        with pytest.raises(ValidationError):
            RecruitmentRequest(position=family, priorities={"Goalscoring output": 3})


def test_centre_back_relative_priority_and_constraints():
    scoring = "Goalscoring output"
    state, _ = merge(None, BriefPatch(position="cb", max_value_eur=29_999_999,
                                       priorities=[AttributeChange(name=scoring, priority=3)]))
    state, notes = merge(state, BriefPatch(emphasis="increase", emphasis_attribute=scoring))
    assert state.priorities == {scoring: 4}
    assert "entire recruitment score" in notes[0]
    state, _ = merge(state, BriefPatch(priorities=[AttributeChange(name="Aerial ability", priority=3)]))
    before = normalized_weights(state.priorities)[scoring]
    state, _ = merge(state, BriefPatch(emphasis="increase", emphasis_attribute=scoring))
    assert normalized_weights(state.priorities)[scoring] > before
    state, _ = merge(state, BriefPatch(max_age=24))
    state, _ = merge(state, BriefPatch(emphasis="remove", emphasis_attribute="Aerial ability"))
    assert state.position == "cb" and state.max_value_eur == 29_999_999 and state.max_age == 24
    assert normalized_weights(state.priorities) == {scoring: 1}


@pytest.mark.parametrize("position,initial,added", [
    ("st", "Defensive contribution", "Interceptions"),
    ("cdm", "Creativity", "Goalscoring output"),
    ("wing", "Aerial ability", "Dribbling"),
    ("fb", "Goalscoring output", "Defensive contribution"),
])
def test_follow_ups_activate_compatible_attributes(position, initial, added):
    state, _ = merge(None, BriefPatch(position=position, priorities=[AttributeChange(name=initial, priority=3)]))
    revised, _ = merge(state, BriefPatch(emphasis="increase", emphasis_attribute=added))
    assert revised.position == position and revised.priorities == {initial: 3, added: 3}
    unchanged, _ = merge(revised, BriefPatch())
    assert unchanged == revised

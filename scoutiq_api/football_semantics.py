"""Football terminology and deterministic execution policy for recruitment briefs."""
from dataclasses import dataclass
from .recruitment_outcomes import RecruitmentIssue, evidence_limit

PROMPT_VERSION = "football-semantics-v1"
ROLE_GUIDANCE = {
    "st": "Number nine, poacher and penalty-box striker suggest goalscoring output and goal threat. Clinical suggests finishing overperformance; target man suggests aerial ability. False nine or deep-lying forward can suggest chance creation, not verified movement.",
    "wing": "Direct winger and one-versus-one specialist suggest dribbling. Wide playmaker suggests chance creation. Touchline delivery suggests crossing; inverted or goalscoring winger suggests goal threat, not verified movement or preferred foot.",
    "cam": "Number ten and advanced playmaker suggest creativity; splitting lines with passes can mean Through passing. Between-the-lines movement is unavailable.",
    "cm": "Number eight or box-to-box suggests progression and defensive contribution. Metronome or tempo controller suggests passing quality and progression as partial proxies; no measured tempo control.",
    "cdm": "Number six, anchor and holding midfielder suggest this family. Destroyer suggests ball recovery and tackling; passing-lane reader suggests interceptions; regista or deep distributor can mean Distribution. Use context when regista could mean central midfield.",
    "cb": "Ball-playing defender suggests progression and pass completion. Stopper or no-nonsense defender suggests defensive contribution or clearances. Aerially dominant refers to aerial ability.",
    "fb": "Wing-back belongs here. Overlapping or attacking full-back suggests crossing, progression or chance creation. Inverted full-back may suggest pass completion and progression; movement patterns are unverified.",
    "gk": "Sweeper keeper suggests Sweeping; shot stopper suggests Shot stopping; ball-playing or build-up goalkeeper suggests Distribution (launched pass completion only); collecting crosses suggests Cross handling.",
}

AGE_DEFAULTS = {"young": ("max_age", 23), "very_young": ("max_age", 21),
                "prime": ("min_age", 24), "veteran": ("min_age", 30)}

# These are evidence limitations, not scoring definitions.
PROXY_NOTES = {
    "Aerial ability": "Aerial ability captures aerial duel success, one aspect of physical presence. Strength itself is unmeasured.",
    "Interceptions": "Interceptions capture observed defensive actions. Anticipation itself is unmeasured.",
    "Possession retention": "Dispossession avoidance captures one type of turnover. Performance under pressure is unmeasured.",
    "Defensive contribution": "Defensive actions capture observed volume. Tactical positioning and work rate are unmeasured.",
    "Passing quality": "Pass completion captures one aspect of possession. Tempo and pass difficulty are unmeasured.",
    "Distribution": "The registered distribution measures capture one aspect of distribution. Build-up behavior is unmeasured.",
    "Ball progression": "Recorded progression captures movement of the ball. Tactical movement and pace are unmeasured.",
    "Crossing": "Box deliveries capture crossing output. Overlapping runs are unmeasured.",
    "Goal threat": "Expected goals capture observed shot threat. Tactical positioning and movement are unmeasured.",
}


@dataclass
class Decision:
    questions: list[str]
    notes: list[str]
    issues: list[RecruitmentIssue]


def decide(requirements, family, attributes) -> Decision:
    """Derive blockers from evidence categories and validate position-specific mappings."""
    questions, notes, issues = [], [], []
    for item in requirements:
        if item.position is not None and item.position != family:
            questions.append("Which single position should this search target?")
            continue
        # A direct filter's explanatory label cannot change scoring. Actual
        # scoring changes are validated independently against the registry.
        if item.attribute is not None and item.attribute not in attributes and (
            item.category not in {"direct", "unsupported"} or item.priority is not None
        ):
            questions.append(f'ScoutIQ cannot evaluate “{item.text}” with that statistic for this position. Can the search proceed without it?')
            continue
        if item.category == "invalid" or (item.blocks and (item.mandatory or item.category == "assumed")) or (
            item.mandatory and item.category in {"unsupported", "proxy", "assumed"}
        ) or (
            item.mandatory and item.historical_scope in {"career", "current"}
        ):
            if item.mandatory and (item.category in {"unsupported", "proxy"} or item.historical_scope in {"career", "current"}):
                kind, explanation = evidence_limit(item.text)
                code = {"threshold": "unsupported_threshold", "historical": "unsupported_historical"}.get(
                    kind, "unsupported_mandatory")
                issue = RecruitmentIssue(code, explanation + " Continue without this requirement?",
                                         "omit_requirement", ("Continue without it", "Revise the brief"))
            else:
                issue = RecruitmentIssue("semantic_ambiguity", item.question or
                                         f'“{item.text}” needs a specific value or choice. What should ScoutIQ use?')
            issues.append(issue)
            questions.append(issue.message)
        elif item.historical_scope == "season_participation":
            notes.append("League or club experience is limited to recorded participation in the selected season.")
        elif item.historical_scope in {"career", "current"}:
            notes.append("Career history and current club status are outside the available historical snapshot.")
        elif item.category == "proxy":
            note = PROXY_NOTES.get(item.attribute) or item.limitation
            if note:
                notes.append(note)
        elif item.category == "unsupported":
            _, explanation = evidence_limit(item.text)
            notes.append(explanation + " This preference was excluded from ranking.")
        elif item.category == "assumed":
            notes.append(item.limitation or f'“{item.text}” was left outside the ranking criteria.')
    return Decision(list(dict.fromkeys(questions)), list(dict.fromkeys(notes)), issues)

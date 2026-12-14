"""Evidence-based eligibility for historical similarity and future recruitment."""

from typing import Literal

from pydantic import BaseModel, Field

from scoutiq_ingest.metrics import METRICS, TEMPLATES
from .position_evidence import PositionEvidence, summarize_positions


FALLBACK = {"forward": "st", "midfielder": "cm", "defender": "cb"}
GROUPS = {
    "st": {"forward", "midfielder"}, "wing": {"forward", "midfielder"},
    "cam": {"midfielder"}, "cm": {"midfielder"}, "cdm": {"midfielder"},
    "cb": {"defender"}, "fb": {"defender"}, "gk": {"goalkeeper"},
}
OUTFIELD_GROUPS = {"defender", "midfielder", "forward"}
MIN_EVIDENCE_MINUTES = 450
CB_CLEARANCES = 2.5


class RoleEvidence(BaseModel):
    template: str
    label: str
    basis: Literal["verified", "inferred"]
    source: str
    explanation: str
    characteristics: list[str] = Field(default_factory=list)


class AnalysisRole(BaseModel):
    recorded_positions: list[str]
    template: str | None
    label: str
    basis: Literal["verified", "inferred", "broad_fallback"]
    compatible_positions: list[str]
    roles: list[RoleEvidence] = Field(default_factory=list)
    explanation: str = ""
    position_evidence: PositionEvidence | None = None


class RoleCompatibility(BaseModel):
    status: Literal["verified_direct", "verified_versatile", "inferred", "insufficient_evidence", "incompatible"]
    evidence: RoleEvidence | None = None
    explanation: str

    @property
    def eligible(self):
        return self.status in {"verified_direct", "verified_versatile", "inferred"}


def infer_role(profile, *, cb_clearances=CB_CLEARANCES):
    primary = profile.position
    observations = profile.metric_observations or {}
    recorded = observations.get("_recorded_positions") or [primary]
    groups = set(recorded)
    roles = []

    def add(template, explanation, *characteristics, basis="inferred"):
        if any(item.template == template for item in roles):
            return
        roles.append(RoleEvidence(
            template=template, label=TEMPLATES[template][0], basis=basis,
            source="Season position group" if basis == "verified" else "Club-season statistics",
            explanation=explanation, characteristics=[trait for trait in characteristics if trait],
        ))

    def value(key):
        number = METRICS[key].value(observations, profile.minutes)
        return float(number) if number is not None else None

    def at_least(key, limit):
        result = value(key)
        return result is not None and result >= limit

    def below(key, limit):
        result = value(key)
        return result is not None and result < limit

    if primary == "goalkeeper":
        add("gk", "The season source records goalkeeper.", basis="verified")
    elif profile.minutes >= MIN_EVIDENCE_MINUTES:
        # Independent checks preserve overlapping evidence. The first supported
        # role is the default lens, with the recorded primary group taking precedence.
        if "defender" in groups:
            if (at_least("box_crosses", .20) and (at_least("progress", 3) or at_least("carries", 1.5))
                    or at_least("carries", 3) and at_least("takeons", .8)):
                add("fb", "The defender's crossing and progression or carrying and take-ons resemble a wide defensive role.",
                    "Distribution-led" if at_least("progress", 6) else "",
                    "Carry-led" if at_least("carries", 3) else "")
            if (at_least("clearances", cb_clearances) and at_least("aerial", 45)
                    and below("box_crosses", .25) and below("carries", 3.2)):
                add("cb", "The defender's clearances, aerial results and limited wide progression resemble a centre-back role.",
                    "Distribution-led" if at_least("progress", 5) and at_least("pass_pct", 85) else "",
                    "High clearance volume" if at_least("clearances", 5) else "")
        if "forward" in groups:
            if (at_least("carries", 2.5) and at_least("takeons", .8)
                    or at_least("box_crosses", .35) and at_least("xag", .15) and at_least("carries", 1.6)):
                add("wing", "The forward's carrying and take-ons or crossing and chance creation resemble a wide attacker.",
                    "Chance creation" if at_least("xag", .25) else "")
            if at_least("npxg", .28) and at_least("box_touches", 2) and below("carries", 3.2):
                add("st", "The forward's shot quality volume and box involvement resemble a striker.")
        if "midfielder" in groups:
            tackles, interceptions = value("tackles_won"), value("interceptions")
            if (tackles is not None and interceptions is not None and tackles + interceptions >= 2
                    and at_least("recoveries", 4.5) and below("xag", .18)):
                add("cdm", "The midfielder's ball-winning and recoveries with lower chance creation resemble a defensive midfielder.")
            if at_least("pass_pct", 80) and at_least("progress", 3) and at_least("recoveries", 4):
                add("cm", "The midfielder's passing, progression and recoveries resemble a central midfielder.")
            if at_least("xag", .20) and at_least("keys", 1.9):
                add("cam", "The midfielder's expected assisted goals and key passes resemble a creative midfielder.")

        # Preserve the first supported lens. These additional routes require
        # multiple observed responsibilities and a corresponding source group.
        if ("defender" in groups and at_least("tackles_won", 1.2)
                and at_least("interceptions", .75) and at_least("progress", 3)
                and at_least("box_touches", 1.5) and below("aerial", 45)):
            add("fb", "Defensive contributions, progression and attacking-box involvement support a full-back lens.")
        if ("midfielder" in groups and at_least("recoveries", 4.5)
                and at_least("interceptions", .75) and at_least("tackles_won", .75)
                and at_least("pass_pct", 80) and at_least("progress", 4)):
            add("cdm", "Ball recovery, defensive actions and distribution support a defensive-midfield lens.")
        if ("forward" in groups and at_least("npxg", .20) and at_least("shots", 2.5)
                and at_least("box_touches", 5)):
            add("st", "Shot frequency, expected goals and penalty-area involvement support a central-forward lens.")

    roles.sort(key=lambda evidence: TEMPLATES[evidence.template][1] != primary)
    if roles:
        return select_role(recorded, roles, roles[0])
    template = FALLBACK.get(primary)
    reason = ("Fewer than 450 minutes for statistical role inference." if profile.minutes < MIN_EVIDENCE_MINUTES
              else "The available observations do not establish a functional role.")
    return AnalysisRole(recorded_positions=recorded, template=template, label=f"{primary.capitalize()} (broad analysis)",
                        basis="broad_fallback", compatible_positions=[primary] if template else [],
                        explanation=reason)


def select_role(recorded, roles, evidence):
    return AnalysisRole(recorded_positions=recorded, roles=roles, template=evidence.template,
                        label=evidence.label, basis=evidence.basis,
                        compatible_positions=sorted(GROUPS[evidence.template]), explanation=evidence.explanation)


def resolve_role(profile, starts=None, *, cb_clearances=CB_CLEARANCES):
    original = infer_role(profile, cb_clearances=cb_clearances)
    if starts is None:
        return original
    evidence = summarize_positions(starts, original.template)
    primary = evidence.primary_family
    if (evidence.confidence == "conflicting"
            or primary and (primary == "gk") != (profile.position == "goalkeeper")
            or not primary and evidence.total_starts >= 5):
        return original.model_copy(update={
            "basis": "broad_fallback", "roles": [], "position_evidence": evidence,
            "explanation": "The recorded starts do not establish a compatible historical position.",
        })
    if primary is None:
        return original.model_copy(update={"position_evidence": evidence, "explanation":
            original.explanation + " Starting-position evidence is missing or limited."})
    roles = [
        RoleEvidence(template=family, label=TEMPLATES[family][0], basis="verified", source=evidence.source,
                     explanation=f"Recorded lineup evidence includes {count} of {evidence.total_starts} starts in this family.")
        for family,count in sorted(evidence.families.items())
    ]
    chosen = next(role for role in roles if role.template == primary)
    return select_role(original.recorded_positions, roles, chosen).model_copy(update={"position_evidence": evidence})


def assess_compatibility(template, candidate):
    """Gate on evidence for the requested lens, independent of preferred role."""
    if template not in GROUPS:
        return RoleCompatibility(status="insufficient_evidence", explanation="No functional reference lens is available.")
    recorded = set(candidate.recorded_positions)
    if (template == "gk") != ("goalkeeper" in recorded):
        return RoleCompatibility(status="incompatible", explanation="The recorded season position groups differ.")
    for evidence in candidate.roles:
        if evidence.template == template:
            status = "inferred"
            if evidence.basis == "verified":
                status = "verified_direct" if candidate.template == template else "verified_versatile"
            return RoleCompatibility(status=status, evidence=evidence, explanation=evidence.explanation)
    if recorded & OUTFIELD_GROUPS and not recorded & GROUPS[template]:
        return RoleCompatibility(status="incompatible", explanation="The recorded season position groups differ.")
    return RoleCompatibility(status="insufficient_evidence",
                             explanation="The profile has insufficient evidence for the selected role.")


def compatible_role(reference, candidate):
    return reference.basis != "broad_fallback" and assess_compatibility(reference.template, candidate).eligible

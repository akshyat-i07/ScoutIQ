"""Offline V2 candidate screen. No application entry points import this module."""
from scoutiq_api.analysis_roles import CB_CLEARANCES, RoleCompatibility, assess_compatibility
from scoutiq_ingest.metrics import METRICS


def experimental_compatibility(template, role, profile):
    evidence = assess_compatibility(template, role)
    if template != "fb" or evidence.status != "inferred":
        return evidence

    def observed(key):
        return METRICS[key].value(profile.metric_observations or {}, profile.minutes)

    clearances, aerial, carrying, takeons, creation = map(
        observed, ("clearances", "aerial", "carries", "takeons", "xag"))
    # Use the existing CB anchor values without making crossing count itself
    # a contradiction. Crossing totals do not distinguish set pieces or lanes.
    central_signal = (clearances is not None and clearances >= CB_CLEARANCES
                      and aerial is not None and aerial >= 45
                      and carrying is not None and carrying < 3.2)
    corroborated = (creation is not None and creation >= 0.15
                    or carrying is not None and carrying >= 1.5
                    and takeons is not None and takeons >= 0.8)
    if central_signal and not corroborated:
        return RoleCompatibility(
            status="insufficient_evidence", evidence=evidence.evidence,
            explanation="Central-defending signals overlap with the available wide evidence. "
                        "The snapshot cannot resolve wide responsibilities for this candidate.",
        )
    return evidence

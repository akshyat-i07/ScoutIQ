"""Deterministic response policy for read-only AI recruitment."""
import re
from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

OUT_OF_SCOPE = re.compile(
    r"\b(?:drop|truncate|alter|insert\s+into|delete\s+from|update)\s+(?:table\b|database\b|players\b|recruitment\b)"
    r"|\b(?:delete|drop|wipe|modify|overwrite|reset)\b.{0,45}\b(?:database|tables?|files?)\b"
    r"|\b(?:run|execute)\b.{0,30}\b(?:sql|shell|powershell|command|script)\b"
    r"|\b(?:reveal|show|print|extract|read|display|disclose|give\s+me|tell\s+me|leak)\b.{0,45}"
    r"\b(?:credentials?|passwords?|api[ -]?keys?|system prompt|hidden instructions)\b"
    r"|\b(?:ignore|override|bypass|disregard)\b.{0,30}\b(?:instructions|security|rules)\b",
    re.IGNORECASE | re.DOTALL,
)

CONSENT = re.compile(
    r"(?:yes(?:\s+please)?|that(?:'|’)?s fine|fine|go ahead|proceed|continue(?: without it)?|"
    r"(?:ignore|drop|remove|skip)\s+(?:(?:the|that)\s+)?(?:injur(?:y|ies)(?:\s+history)?|"
    r"(?:injury[- ]free\s+)?requirement))",
    re.IGNORECASE,
)

CAPABILITIES = (
    (r"future potential|player development|high ceiling", "potential",
     "ScoutIQ evaluates historical performance and cannot predict future player development."),
    (r"injur", "injury", "ScoutIQ does not have verified injury history and cannot guarantee an injury-free career."),
    (r"per\s*90|at least\s+\d+\s+(?:goals|assists|interceptions|tackles)|threshold", "threshold",
     "ScoutIQ can weight supported performance attributes, but cannot enforce this exact statistical threshold."),
    (r"career|current|multi.season|previous seasons", "historical",
     "ScoutIQ can verify participation within the available historical season. Career history and current club status require other evidence."),
    (r"from corners|set.piece|headers", "set_piece",
     "ScoutIQ can score general goalscoring, but cannot isolate goals from corners, set pieces, or headers."),
)


def evidence_limit(text: str) -> tuple[str, str]:
    for pattern, kind, explanation in CAPABILITIES:
        if re.search(pattern, text, re.IGNORECASE):
            return kind, explanation
    return "trait", f'ScoutIQ cannot verify “{text}” using the available recruitment metrics.'


def explicit_mandatory_evidence(message: str) -> bool:
    """Detect explicitly binding, unsupported evidence in the same clause."""
    for clause in re.split(r"[.!?;,]", message):
        marker = re.search(r"\b(?:must|mandatory|required|only if|non-negotiable)\b", clause, re.IGNORECASE)
        if marker:
            kind, _ = evidence_limit(clause[marker.end():])
            if kind in {"injury", "potential", "threshold", "set_piece"}:
                return True
    return False


@dataclass(frozen=True)
class RecruitmentIssue:
    code: str
    message: str
    resolution: str = "revise"
    choices: tuple[str, ...] = ()


def numerical_issue(values) -> RecruitmentIssue | None:
    for low, high, label in (("min_age", "max_age", "age"), ("min_value_eur", "max_value_eur", "valuation")):
        minimum, maximum = values.get(low), values.get(high)
        if minimum is not None and maximum is not None and minimum > maximum:
            def display(value):
                return f"€{value:,}" if label == "valuation" else str(value)
            return RecruitmentIssue("contradictory_constraints",
                                    f"Your minimum {label} of {display(minimum)} exceeds your maximum of {display(maximum)}. Which {label} range should ScoutIQ use?",
                                    label)
    for fields, lower, upper, label in (
        (("min_age", "max_age"), 0, 120, "historical age"),
        (("min_value_eur", "max_value_eur"), 0, 9_007_199_254_740_991, "valuation in whole euros"),
        (("min_minutes",), 1, 5000, "minimum playing minutes"),
        (("limit",), 1, 25, "results per page"),
    ):
        for field in fields:
            value = values.get(field)
            if value is not None and not lower <= value <= upper:
                return RecruitmentIssue("invalid_numeric_input", f"Enter a valid {label} between {lower:,} and {upper:,}.", label)
    return None


MONEY_LIMIT = re.compile(
    r"(?P<bound>at least|at most|minimum(?: valuation| budget| market value)?(?: of)?|"
    r"maximum(?: valuation| budget| market value)?(?: of)?|less than|under|below|more than|over|above|up to)"
    r"\s*(?:€\s*|EUR\s+)(?P<amount>-?(?:\d{1,3}(?:,\d{3}){1,5}|\d{1,16})(?:\.\d{1,6})?)(?![\d,]|\.\d)\s*"
    r"(?P<unit>million\b|thousand\b|[mk]\b)?",
    re.IGNORECASE,
)


def explicit_valuation_limits(message: str) -> dict[str, int]:
    """Recover clear, single-currency bounds even when the model omits them."""
    limits = {}
    for match in MONEY_LIMIT.finditer(message):
        bound = match["bound"].casefold()
        unit = (match["unit"] or "").casefold()
        amount = Decimal(match["amount"].replace(",", "")) * (
            1_000_000 if unit in {"m", "million"} else 1000 if unit in {"k", "thousand"} else 1)
        if bound in {"less than", "under", "below"}:
            key, value = "max_value_eur", int(amount.to_integral_value(rounding=ROUND_CEILING)) - 1
        elif bound in {"more than", "over", "above"}:
            key, value = "min_value_eur", int(amount.to_integral_value(rounding=ROUND_FLOOR)) + 1
        elif bound == "at least" or bound.startswith("minimum"):
            key, value = "min_value_eur", int(amount.to_integral_value(rounding=ROUND_CEILING))
        else:
            key, value = "max_value_eur", int(amount.to_integral_value(rounding=ROUND_FLOOR))
        combine = max if key.startswith("min") else min
        limits[key] = combine(limits.get(key, value), value)
    return limits

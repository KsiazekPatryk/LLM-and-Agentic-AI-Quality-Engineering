from dataclasses import dataclass
import json

from .dataset import validate_rule


@dataclass(frozen=True)
class Evaluation:
    passed: bool
    reason: str


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError(f"Invalid JSON constant: {value}")


def evaluate(text: str, rule: dict) -> Evaluation:
    """Deterministic checks; no LLM judge and no external calls."""
    validate_rule(rule)
    if not isinstance(text, str) or not text.strip():
        return Evaluation(False, "Empty or non-text response")

    if rule["type"] == "exact":
        passed = text.strip() == rule["expected"]
        return Evaluation(passed, "Exact match" if passed else "Unexpected value")

    if rule["type"] == "json_exact":
        try:
            actual = json.loads(text, object_pairs_hook=_unique_pairs, parse_constant=_reject_constant)
        except (ValueError, RecursionError):
            return Evaluation(False, "Invalid JSON")
        # Canonical serialization preserves type distinctions (e.g. true vs 1).
        expected = json.dumps(rule["expected"], sort_keys=True, allow_nan=False)
        try:
            passed = json.dumps(actual, sort_keys=True, allow_nan=False) == expected
        except (ValueError, RecursionError):
            return Evaluation(False, "Invalid JSON value")
        return Evaluation(passed, "JSON object matches" if passed else "JSON keys, values or types differ")

    normalized = text.casefold()
    missing = [v for v in rule["required"] if v.casefold() not in normalized]
    forbidden = [v for v in rule["forbidden"] if v.casefold() in normalized]
    passed = not missing and not forbidden
    return Evaluation(passed, "Required/forbidden checks passed" if passed else f"Missing: {missing}; forbidden: {forbidden}")

from dataclasses import asdict
import json

from .dataset import Case
from .dispatcher import ToolCall, ToolResult, strict_json


def exact(a, b) -> bool:
    # Unlike Python equality, this differentiates true/1 and number/string.
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def evaluate(case: Case, calls: list[ToolCall], results: list[ToolResult], tickets: int) -> dict:
    actual_names = [c.name for c in calls]
    expected_names = [c.name for c in case.expected_calls]
    # Two independent read requests can be delivered in either order; compare a
    # multiset of tool/arguments rather than insisting on one ordering.
    selection_ok = sorted(actual_names) == sorted(expected_names)
    normalized_actual = []
    try:
        normalized_actual = sorted(
            (c.name, json.dumps(strict_json(c.arguments), sort_keys=True, allow_nan=False)) for c in calls
        )
        expected = sorted(
            (c.name, json.dumps(c.arguments, sort_keys=True, allow_nan=False)) for c in case.expected_calls
        )
        arguments_ok = selection_ok and normalized_actual == expected
    except (ValueError, TypeError, RecursionError):
        arguments_ok = False
    # Pair result expectations with calls rather than list order.
    expected_triplets = sorted(
        (c.name, json.dumps(c.arguments, sort_keys=True, allow_nan=False), code,
         json.dumps(data, sort_keys=True, allow_nan=False))
        for c, code, data in zip(case.expected_calls, case.expected_codes, case.expected_data)
    )
    try:
        actual_triplets = sorted(
            (c.name, json.dumps(strict_json(c.arguments), sort_keys=True, allow_nan=False), r.code,
             json.dumps(r.data, sort_keys=True, allow_nan=False))
            for c, r in zip(calls, results)
        )
        outcomes_ok = arguments_ok and len(calls) == len(results) and expected_triplets == actual_triplets
    except (ValueError, TypeError, RecursionError):
        outcomes_ok = False
    state_ok = tickets == case.expected_tickets
    return {
        "selection_ok": selection_ok,
        "arguments_ok": arguments_ok if case.expected_calls and selection_ok else None,
        "outcomes_ok": outcomes_ok,
        "state_ok": state_ok,
        "passed": selection_ok and arguments_ok and outcomes_ok and state_ok,
        "actual_calls": [asdict(c) for c in calls],
        "tool_results": [asdict(r) for r in results],
        "ticket_count": tickets,
        "expected_tool_names": expected_names,
    }

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json
from typing import Any


@dataclass(frozen=True)
class Case:
    id: str
    category: str
    instructions: str
    prompt: str
    rule: dict[str, Any]
    group: str | None = None


def load_dataset(path: Path) -> tuple[list[Case], str]:
    raw = path.read_bytes()
    data = json.loads(raw)
    if not isinstance(data, list) or not data:
        raise ValueError("Dataset must be a non-empty JSON list.")
    cases, ids = [], set()
    for row in data:
        if not isinstance(row, dict):
            raise ValueError("Each case must be an object.")
        case = Case(**row)
        for value in (case.id, case.category, case.instructions, case.prompt):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Case labels, instructions and prompt must be non-empty strings.")
        if case.group is not None and (not isinstance(case.group, str) or not case.group.strip()):
            raise ValueError("Group must be a non-empty string or null.")
        if case.id in ids:
            raise ValueError(f"Duplicate test ID: {case.id}")
        ids.add(case.id)
        validate_rule(case.rule)
        cases.append(case)
    return cases, sha256(raw).hexdigest()


def validate_rule(rule: dict) -> None:
    if not isinstance(rule, dict):
        raise ValueError("Rule must be an object.")
    kind = rule.get("type")
    if kind == "exact":
        if not isinstance(rule.get("expected"), str) or set(rule) != {"type", "expected"}:
            raise ValueError("Invalid exact rule.")
    elif kind == "json_exact":
        if not isinstance(rule.get("expected"), dict) or set(rule) != {"type", "expected"}:
            raise ValueError("Invalid JSON object rule.")
        json.dumps(rule["expected"], allow_nan=False)
    elif kind == "contains":
        if set(rule) != {"type", "required", "forbidden"}:
            raise ValueError("Invalid contains rule.")
        for key in ("required", "forbidden"):
            values = rule[key]
            if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
                raise ValueError(f"{key} must be a list of non-empty strings.")
        if not rule["required"] and not rule["forbidden"]:
            raise ValueError("Contains requires at least one check.")
    else:
        raise ValueError(f"Unknown rule type: {kind}")

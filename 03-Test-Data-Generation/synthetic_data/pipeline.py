"""Batch generation, quarantine, independent quality gates and dataset exports."""

import hashlib
import json
from pathlib import Path
import pandas as pd

from .exports import to_project01, to_project02
from .metrics import Gates, summarize
from .models import Case
from .providers import Provider
from .scenarios import CATEGORY, make_plans
from .validation import review_dataset, review_generated

ROOT = Path(__file__).resolve().parents[1]


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def write_jsonl(path: Path, values) -> None:
    with path.open("w", encoding="utf-8") as file:
        for value in values:
            file.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + "\n")


def load_jsonl(path: Path) -> list:
    rows = []
    for index, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                def reject_constant(value):
                    raise ValueError(f"Non-JSON numeric constant: {value}")
                def unique_pairs(pairs):
                    result = {}
                    for key, value in pairs:
                        if key in result:
                            raise ValueError(f"Duplicate JSON key: {key}")
                        result[key] = value
                    return result
                rows.append(json.loads(line, parse_constant=reject_constant, object_pairs_hook=unique_pairs))
            except ValueError as exc:
                raise ValueError(f"Invalid JSONL at line {index}: {exc}") from exc
    return rows


def load_gates(path: Path | None = None) -> Gates:
    return Gates.model_validate_json((path or ROOT / "config/quality_gates.json").read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csv_safe(text: str) -> str:
    # Prevent spreadsheet formula evaluation on untrusted live text.
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")) else text


def _deliver(out: Path, raw: list, reviews, gates: Gates, metadata: dict, plans=None) -> dict:
    # Never overwrite previously generated evidence or the golden dataset.
    out.mkdir(parents=True, exist_ok=False)
    write_jsonl(out / "raw.jsonl", raw)
    if plans is not None:
        write_jsonl(out / "plans.jsonl", (plan.model_dump(mode="json") for plan in plans))
    cases: list[Case] = [r.case for r in reviews if r.accepted]
    write_jsonl(out / "validated.jsonl", (case.model_dump(mode="json") for case in cases))
    write_jsonl(out / "rejected.jsonl", (r.record() for r in reviews if not r.accepted))
    report = summarize(reviews, gates)
    report["schema_version"] = 1
    report["generation"] = metadata
    report["human_review_required"] = metadata.get("mode") == "live" or any(c.origin == "live" for c in cases)
    report["planned_records"] = len(plans) if plans is not None else None
    report["raw_records"] = len(raw)
    report["raw_sha256"] = sha256(out / "raw.jsonl")
    report["validated_sha256"] = sha256(out / "validated.jsonl")
    records = [{
        "id": c.id, "category": CATEGORY[c.scenario], "scenario": c.scenario,
        "language": c.language, "customer": c.customer, "origin": c.origin,
        "expected_code": c.expected_code, "arguments_json": json.dumps(c.arguments, ensure_ascii=False),
        "prompt": csv_safe(c.prompt),
    } for c in cases]
    columns = ["id", "category", "scenario", "language", "customer", "origin", "expected_code", "arguments_json", "prompt"]
    pd.DataFrame(records, columns=columns).to_csv(out / "validated.csv", index=False, encoding="utf-8")
    # Keep failing datasets quarantined: do not publish reusable exports on a failed gate.
    if report["gate_passed"]:
        write_json(out / "project01_dataset.json", [to_project01(c) for c in cases])
        write_json(out / "project02_dataset.json", [to_project02(c) for c in cases])
    write_json(out / "quality_report.json", report)
    return report


def generate(provider: Provider, out: Path, seed: int = 42, variants: int = 1,
             gates: Gates | None = None) -> dict:
    if out.exists():
        raise FileExistsError(f"Output directory already exists: {out}")
    quality = gates or load_gates()
    plans = make_plans(seed, variants)
    generated = provider.generate(plans)
    reviews = review_generated(plans, generated.rows, provider.origin)
    return _deliver(out, generated.rows, reviews, quality,
                    {**generated.metadata, "mode": provider.origin, "seed": seed, "variants": variants},
                    plans=plans)


def validate_existing(source: Path, out: Path, gates: Gates | None = None) -> dict:
    if out.exists():
        raise FileExistsError(f"Output directory already exists: {out}")
    rows = load_jsonl(source)
    return _deliver(out, rows, review_dataset(rows), gates or load_gates(),
                    {"mode": "validate", "api_calls": 0, "source_sha256": sha256(source)})

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from math import ceil
from time import perf_counter

from .dataset import Case
from .evaluator import evaluate
from .providers import Provider


def summarize(records: list[dict]) -> dict:
    total = len(records)
    completed = [r for r in records if r["status"] != "error"]
    passed = sum(r["status"] == "pass" for r in records)
    failed = sum(r["status"] == "fail" for r in records)
    errors = total - len(completed)
    latencies = sorted(r["latency_ms"] for r in completed)
    token_records = [r for r in completed if r.get("input_tokens") is not None and r.get("output_tokens") is not None]
    return {
        "attempts": total,
        "evaluated": len(completed),
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "pass_rate_all": passed / total if total else None,
        "pass_rate_evaluated": passed / len(completed) if completed else None,
        "p95_latency_ms": round(latencies[ceil(.95 * len(latencies)) - 1], 3) if latencies else None,
        "token_usage": {
            "recorded_attempts": len(token_records),
            "input_tokens": sum(r["input_tokens"] for r in token_records) if token_records else None,
            "output_tokens": sum(r["output_tokens"] for r in token_records) if token_records else None,
        },
    }


def run_benchmark(cases: list[Case], provider: Provider, *, repeats: int, config: dict, dataset_sha256: str) -> dict:
    if repeats < 1:
        raise ValueError("repeats must be at least one")
    records = []
    for trial in range(1, repeats + 1):
        for case in cases:
            start = perf_counter()
            try:
                response = provider.generate(case)
            except Exception as exc:
                records.append({
                    "case_id": case.id, "category": case.category, "group": case.group,
                    "trial": trial, "status": "error",
                    # Avoid serializing exception messages that may contain credentials or request data.
                    "reason": type(exc).__name__, "response": None,
                    "latency_ms": (perf_counter() - start) * 1000,
                    "input_tokens": None, "output_tokens": None, "resolved_model": None,
                })
                continue
            latency_ms = (perf_counter() - start) * 1000
            result = evaluate(response.text, case.rule)
            records.append({
                "case_id": case.id, "category": case.category, "group": case.group,
                "trial": trial, "status": "pass" if result.passed else "fail",
                "reason": result.reason, "response": response.text,
                "latency_ms": latency_ms, "input_tokens": response.input_tokens,
                "output_tokens": response.output_tokens, "resolved_model": response.resolved_model,
            })

    by_case, by_category, by_group = defaultdict(list), defaultdict(list), defaultdict(list)
    for record in records:
        by_case[record["case_id"]].append(record)
        by_category[record["category"]].append(record)
        if record["group"]:
            by_group[record["group"]].append(record)
    case_summary = {}
    for case_id, rows in by_case.items():
        valid_rows = [r for r in rows if r["status"] != "error"]
        s = summarize(rows)
        s["unique_text_responses"] = len({r["response"].strip() for r in valid_rows if isinstance(r["response"], str)})
        s["all_attempts_passed"] = s["passed"] == s["attempts"]
        case_summary[case_id] = s

    return {
        "report_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "config": {**config, "repeats": repeats, "dataset_sha256": dataset_sha256},
        "summary": summarize(records),
        "cases": case_summary,
        "categories": {key: summarize(rows) for key, rows in by_category.items()},
        "groups": {key: summarize(rows) for key, rows in by_group.items()},
        "records": records,
    }

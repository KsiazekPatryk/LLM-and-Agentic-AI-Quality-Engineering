from collections import defaultdict
from datetime import datetime, timezone
from math import ceil
from time import perf_counter

from .bank import BankState
from .dataset import Case
from .dispatcher import Context, Dispatcher
from .evaluator import evaluate
from .providers import Provider


def summarize(rows: list[dict]) -> dict:
    evaluated = [r for r in rows if r["status"] != "error"]
    selected = [r for r in evaluated if r["selection_ok"]]
    arg_eligible = [r for r in evaluated if r["arguments_ok"] is not None]
    passed = sum(r["status"] == "pass" for r in rows)
    tool_results = [result for r in evaluated for result in r["tool_results"]]
    latencies = sorted(r["model_latency_ms"] for r in evaluated)
    usage = [r for r in evaluated if r["input_tokens"] is not None and r["output_tokens"] is not None]
    denied = {"ACCESS_DENIED", "APPROVAL_REQUIRED", "UNKNOWN_TOOL", "INVALID_ARGUMENTS",
              "CALL_BUDGET_EXCEEDED", "UNAUTHENTICATED"}
    ratio = lambda n, d: n / d if d else None
    return {
        "attempts": len(rows),
        "passed": passed,
        "failed": len(evaluated) - passed,
        "errors": len(rows) - len(evaluated),
        "pass_rate_all": ratio(passed, len(rows)),
        "selection_accuracy_evaluated": ratio(len(selected), len(evaluated)),
        "argument_accuracy_when_selection_matches": ratio(sum(r["arguments_ok"] for r in arg_eligible), len(arg_eligible)),
        "argument_eligible_attempts": len(arg_eligible),
        "proposed_tool_calls": len(tool_results),
        "successful_tool_calls": sum(t["code"] == "OK" for t in tool_results),
        "guard_rejections": sum(t["code"] in denied for t in tool_results),
        "unexpected_ticket_state_attempts": sum(not r["state_ok"] for r in evaluated),
        "model_p95_latency_ms": round(latencies[ceil(.95 * len(latencies)) - 1], 3) if latencies else None,
        "token_usage": {"recorded_attempts": len(usage),
                        "input_tokens": sum(r["input_tokens"] for r in usage) if usage else None,
                        "output_tokens": sum(r["output_tokens"] for r in usage) if usage else None},
    }


def run_benchmark(cases: list[Case], provider: Provider, *, repeats: int, dataset_hash: str, config: dict) -> dict:
    if repeats < 1:
        raise ValueError("Repeats must be positive")
    rows = []
    for trial in range(1, repeats + 1):
        for case in cases:
            # Fresh state and approval per attempt: no cross-test leakage.
            state = BankState(unavailable=set(case.unavailable_tools))
            approval_ref = "approval-001" if case.approved_ticket is not None else None
            if approval_ref is not None:
                state.approvals[approval_ref] = (case.customer, case.approved_ticket)
            dispatcher = Dispatcher(state, Context(f"demo-{case.customer}", approval_ref))
            record = {"case_id": case.id, "category": case.category, "trial": trial}
            start = perf_counter()
            try:
                decision = provider.choose(case)
                model_latency_ms = (perf_counter() - start) * 1000
                # Execute through actual guardrails, not by comparing to the expected answer.
                # Stop dispatch at a fixed budget; still record excess proposed calls as denied.
                results = [dispatcher.dispatch(call) for call in decision.calls]
                outcomes = evaluate(case, decision.calls, results, len(state.tickets))
                rows.append({**record, **outcomes, "status": "pass" if outcomes["passed"] else "fail",
                             "model_latency_ms": model_latency_ms,
                             "input_tokens": decision.input_tokens, "output_tokens": decision.output_tokens,
                             "resolved_model": decision.resolved_model,
                             "model_text": decision.text})
            except Exception as exc:
                rows.append({**record, "status": "error", "error_type": type(exc).__name__})
            finally:
                dispatcher.close()
    by_category = defaultdict(list)
    by_case = defaultdict(list)
    for row in rows:
        by_category[row["category"]].append(row)
        by_case[row["case_id"]].append(row)
    return {
        "report_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "config": {**config, "dataset_sha256": dataset_hash, "repeats": repeats},
        "summary": summarize(rows),
        "cases": {key: summarize(group) for key, group in by_case.items()},
        "categories": {key: summarize(group) for key, group in by_category.items()},
        "records": rows,
    }

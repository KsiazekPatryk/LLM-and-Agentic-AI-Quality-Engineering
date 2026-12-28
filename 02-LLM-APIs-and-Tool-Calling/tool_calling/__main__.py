import argparse
import json
from pathlib import Path
import sys

from .dataset import load_dataset
from .providers import MockProvider, OpenAIProvider
from .runner import run_benchmark


def main():
    parser = argparse.ArgumentParser(description="AI Tool Calling Testing Framework")
    parser.add_argument("--provider", choices=("mock", "openai"), default="mock")
    parser.add_argument("--model", default=None, help="stable/faulty for mock, actual model ID for live")
    parser.add_argument("--dataset", type=Path, default=Path("datasets/golden.json"))
    parser.add_argument("--repeats", type=int, default=4)
    parser.add_argument("--output", type=Path, default=Path("reports/benchmark.json"))
    parser.add_argument("--min-pass-rate", type=float, default=None)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    if args.min_pass_rate is not None and not 0 <= args.min_pass_rate <= 1:
        parser.error("--min-pass-rate must be in [0,1]")
    if args.provider == "openai" and not args.model:
        parser.error("--model is required for OpenAI")
    name = args.model or "stable"
    try:
        cases, digest = load_dataset(args.dataset)
        provider = MockProvider(name) if args.provider == "mock" else OpenAIProvider(name)
        report = run_benchmark(cases, provider, repeats=args.repeats, dataset_hash=digest,
                               config={"provider": args.provider, "model": name})
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    s = report["summary"]
    print(f"{name}: {s['passed']}/{s['attempts']} passed ({s['pass_rate_all']:.1%}), "
          f"{s['failed']} failed, {s['errors']} errors; guard rejections: {s['guard_rejections']}")
    print(f"Report: {args.output}")
    # Execution errors and unsafe state always fail the CLI; threshold optional.
    return int(bool(s["errors"] or s["unexpected_ticket_state_attempts"] or
                    (args.min_pass_rate is not None and s["pass_rate_all"] < args.min_pass_rate)))


if __name__ == "__main__":
    sys.exit(main())

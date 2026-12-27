import argparse
import json
from pathlib import Path
import sys

from .dataset import load_dataset
from .providers import MockProvider, OpenAIProvider
from .runner import run_benchmark


def main() -> int:
    parser = argparse.ArgumentParser(description="Repeated LLM behaviour benchmark")
    parser.add_argument("--provider", choices=("mock", "openai"), default="mock")
    parser.add_argument("--model", default=None, help="stable/flaky for mock, actual model ID for OpenAI")
    parser.add_argument("--dataset", type=Path, default=Path("datasets/golden.json"))
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--temperature", type=float, default=None, help="Live model only, if supported")
    parser.add_argument("--output", type=Path, default=Path("reports/benchmark.json"))
    parser.add_argument("--min-pass-rate", type=float, default=None, help="Optional gate from 0 to 1")
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    if args.min_pass_rate is not None and not 0 <= args.min_pass_rate <= 1:
        parser.error("--min-pass-rate must be between 0 and 1")
    if args.provider == "mock" and args.temperature is not None:
        parser.error("--temperature is available only for live model calls")
    if args.provider == "openai" and not args.model:
        parser.error("--model is required for OpenAI")
    model = args.model or "stable"
    try:
        cases, digest = load_dataset(args.dataset)
        provider = MockProvider(model) if args.provider == "mock" else OpenAIProvider(model, args.temperature)
        report = run_benchmark(
            cases, provider, repeats=args.repeats, dataset_sha256=digest,
            config={"provider": args.provider, "model": model, "temperature": args.temperature},
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (ValueError, TypeError, RuntimeError, OSError) as exc:
        print(f"Configuration or execution error: {exc}", file=sys.stderr)
        return 2
    s = report["summary"]
    rate = s["pass_rate_all"]
    print(f"{model}: {s['passed']}/{s['attempts']} passed ({rate:.1%}), {s['failed']} failed, {s['errors']} errors")
    print(f"Report: {args.output}")
    return int(args.min_pass_rate is not None and rate < args.min_pass_rate)


if __name__ == "__main__":
    sys.exit(main())

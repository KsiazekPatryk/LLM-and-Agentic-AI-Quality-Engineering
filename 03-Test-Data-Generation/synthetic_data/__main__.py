"""Command line entry point. Default mode is offline; live is separately opt-in."""

import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
from dotenv import load_dotenv

from .pipeline import generate, load_gates, validate_existing
from .providers import MockProvider, OfflineProvider, OpenAIProvider


def main(argv=None) -> int:
    load_dotenv(Path.cwd() / ".env", override=False)
    parser = argparse.ArgumentParser(description="Generate and validate synthetic banking test datasets.")
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate", help="Generate, validate and export a dataset")
    gen.add_argument("--mode", choices=("offline", "mock", "live"), default=None)
    gen.add_argument("--mock-profile", choices=("stable", "faulty"), default="stable")
    gen.add_argument("--seed", type=int, default=42)
    gen.add_argument("--variants", type=int, choices=(1, 2, 3), default=1)
    gen.add_argument("--model")
    gen.add_argument("--max-live-calls", type=int, default=5)
    gen.add_argument("--out", type=Path)
    gen.add_argument("--gates", type=Path)
    val = sub.add_parser("validate", help="Revalidate an existing canonical JSONL")
    val.add_argument("--dataset", required=True, type=Path)
    val.add_argument("--out", type=Path)
    val.add_argument("--gates", type=Path)
    args = parser.parse_args(argv)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    try:
        # Validate config before mode/provider selection or network activity.
        gates = load_gates(args.gates)
        if args.command == "generate":
            mode = args.mode or os.getenv("GENERATION_MODE", "offline")
            if mode not in ("offline", "mock", "live"):
                raise ValueError("Unknown GENERATION_MODE")
            if mode == "live" and args.mode != "live":
                raise ValueError("Live requests require explicit --mode live")
            if mode == "offline":
                provider = OfflineProvider()
            elif mode == "mock":
                provider = MockProvider(args.mock_profile)
            else:
                provider = OpenAIProvider(args.model or os.getenv("OPENAI_MODEL", ""), args.max_live_calls)
            out = args.out or Path("reports") / f"{mode}-{stamp}"
            report = generate(provider, out, seed=args.seed, variants=args.variants, gates=gates)
        else:
            out = args.out or Path("reports") / f"validation-{stamp}"
            report = validate_existing(args.dataset, out, gates)
        print(f"Quality gate: {'PASS' if report['gate_passed'] else 'FAIL'}")
        print(f"Accepted: {report['accepted_records']}/{report['reviewed_records']} | "
              f"Coverage: {report['dataset_coverage']:.1%} | Duplicate rate: {report['duplicate_rate']:.1%}")
        print(f"Report: {out / 'quality_report.json'}")
        return 0 if report["gate_passed"] else 2
    except Exception as exc:
        # Never log exception bodies from API requests (they can contain sensitive data).
        if exc.__class__.__module__.startswith("openai"):
            print(f"Live provider error: {type(exc).__name__}", file=sys.stderr)
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

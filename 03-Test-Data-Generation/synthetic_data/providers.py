"""Provider seam: no OpenAI import or network access in offline/mock mode."""

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
from typing import Protocol

from .models import CandidateBatch, Plan
from .templates import render_prompt

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Generation:
    rows: list[dict]
    metadata: dict = field(default_factory=dict)


class Provider(Protocol):
    origin: str
    def generate(self, plans: list[Plan]) -> Generation: ...


class OfflineProvider:
    origin = "offline"

    def generate(self, plans: list[Plan]) -> Generation:
        return Generation([{"id": p.id, "prompt": render_prompt(p)} for p in plans],
                          {"provider": "faker+templates", "api_calls": 0})


class MockProvider:
    origin = "mock"

    def __init__(self, profile: str = "stable"):
        if profile not in ("stable", "faulty"):
            raise ValueError("Unknown mock profile")
        self.profile = profile

    def generate(self, plans: list[Plan]) -> Generation:
        rows = [{"id": p.id, "prompt": render_prompt(p, offset=1)} for p in plans]
        if self.profile == "faulty" and len(rows) >= 5:
            rows[0]["prompt"] = ""                  # invalid schema
            rows[1]["prompt"] = "Show 999 transactions for ACCT-999."  # changed facts/language
            rows[2]["unexpected"] = True            # unexpected field
            rows.append(rows[3].copy())             # duplicate ID
            rows.pop(4)                             # missing candidate
        return Generation(rows, {"provider": f"mock:{self.profile}", "api_calls": 0})


class OpenAIProvider:
    origin = "live"

    def __init__(self, model: str, max_calls: int = 5, *, client=None):
        if not model or not model.strip():
            raise ValueError("Set OPENAI_MODEL or use --model")
        if type(max_calls) is not int or max_calls < 1:
            raise ValueError("max_calls must be positive")
        if client is None:
            if not os.getenv("OPENAI_API_KEY", "").strip():
                raise ValueError("Set OPENAI_API_KEY before running live requests")
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise RuntimeError("Install requirements-live.txt first") from exc
            client = OpenAI(timeout=45.0, max_retries=0)
        self.client = client
        self.model = model
        self.max_calls = max_calls

    def generate(self, plans: list[Plan]) -> Generation:
        # Bounded batches; reject before any requests if over budget.
        batch_size = 8
        batches = [plans[i:i + batch_size] for i in range(0, len(plans), batch_size)]
        if len(batches) > self.max_calls:
            raise ValueError(f"{len(batches)} live calls required; cap is {self.max_calls}")
        instructions = (ROOT / "prompts/generate_utterances.txt").read_text(encoding="utf-8")
        rows, resolved, input_tokens, output_tokens = [], [], 0, 0
        usage_complete = True
        for batch in batches:
            specifications = [
                p.model_dump(mode="json", include={"id", "language", "arguments"})
                for p in batch
            ]
            response = self.client.responses.parse(
                model=self.model, instructions=instructions,
                input=json.dumps(specifications, ensure_ascii=False),
                text_format=CandidateBatch, max_output_tokens=2500, store=False,
            )
            if response.status != "completed" or response.output_parsed is None:
                raise RuntimeError("Incomplete, refused or unparseable model response")
            # Schema success is not a business oracle; validation still follows.
            rows.extend(item.model_dump(mode="json") for item in response.output_parsed.items)
            resolved.append(response.model)
            usage = response.usage
            if usage is None:
                usage_complete = False
            else:
                input_tokens += usage.input_tokens
                output_tokens += usage.output_tokens
        return Generation(rows, {
            "provider": "openai", "requested_model": self.model,
            "resolved_models": sorted(set(resolved)), "api_calls": len(batches),
            "input_tokens": input_tokens if usage_complete else None,
            "output_tokens": output_tokens if usage_complete else None,
        })

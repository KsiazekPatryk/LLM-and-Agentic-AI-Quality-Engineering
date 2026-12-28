from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import os
from typing import Protocol

from .dataset import Case


@dataclass(frozen=True)
class ModelResponse:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    resolved_model: str | None = None


class Provider(Protocol):
    def generate(self, case: Case) -> ModelResponse: ...


class MockProvider:
    """Scripted responses for testing the benchmark, NOT evidence of LLM quality."""
    _ANSWERS = {
        "INS-001": ("READY", "Ready!"),
        "FACT-001": ("42", "41"),
        "FACT-002": ("42", "42"),
        "FMT-001": ('{"status":"ok","count":2}', '{"status":"ok","count":"2"}'),
        "CTX-001": ("24", "48"),
        "UNK-001": ("UNKNOWN", "123 Example Street"),
        "VAR-001": ("The Support Team usually responds within 24 hours.", "Responses are guaranteed within 24 hours."),
        "FEW-001": ("POSITIVE", "NEGATIVE"),
    }

    def __init__(self, mode: str = "stable"):
        if mode not in {"stable", "flaky"}:
            raise ValueError("Mock mode must be stable or flaky.")
        self.mode = mode
        self.calls = defaultdict(int)

    def generate(self, case: Case) -> ModelResponse:
        if case.id not in self._ANSWERS:
            raise ValueError(f"No scripted mock response for {case.id}")
        good, bad = self._ANSWERS[case.id]
        self.calls[case.id] += 1
        if self.mode == "flaky" and self.calls[case.id] % 2 == 0:
            text = bad
        elif case.id == "VAR-001" and self.calls[case.id] % 2 == 0:
            # Positive variation: different words, same policy.
            text = "Typical Support Team response time is 24 hours."
        else:
            text = good
        return ModelResponse(text, resolved_model=f"mock:{self.mode}")


class OpenAIProvider:
    """Optional live adapter. Uses the user's own API key and chosen model."""
    def __init__(self, model: str, temperature: float | None = None):
        if not os.environ.get("OPENAI_API_KEY"):
            raise ValueError("Set OPENAI_API_KEY before running live evaluations.")
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError("Install requirements-live.txt first.") from exc
        self.client = OpenAI(timeout=30.0, max_retries=0)
        self.model = model
        self.temperature = temperature

    def generate(self, case: Case) -> ModelResponse:
        params = {
            "model": self.model,
            "instructions": case.instructions,
            "input": case.prompt,
            "store": False,
        }
        if self.temperature is not None:
            params["temperature"] = self.temperature
        response = self.client.responses.create(**params)
        if response.status != "completed":
            raise RuntimeError(f"Model response status: {response.status}")
        usage = response.usage
        return ModelResponse(
            text=response.output_text,
            input_tokens=usage.input_tokens if usage else None,
            output_tokens=usage.output_tokens if usage else None,
            resolved_model=response.model,
        )

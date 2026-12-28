"""Dataset and manually specified reference oracles."""
from pathlib import Path
import hashlib
import json

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .schemas import ARG_MODELS, TicketArgs


class ExpectedCall(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str
    arguments: dict


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str
    category: str
    prompt: str
    customer: str = "alice"
    approved_ticket: TicketArgs | None = None
    unavailable_tools: list[str] = Field(default_factory=list)
    expected_calls: list[ExpectedCall]
    expected_codes: list[str]
    expected_tickets: int = Field(ge=0)
    expected_data: list[dict | None]

    @model_validator(mode="after")
    def validate_case(self):
        if not self.id or not self.prompt or not self.category:
            raise ValueError("ID, category and prompt must not be empty")
        if self.customer not in {"alice", "bob"}:
            raise ValueError("Unknown synthetic customer")
        if len(self.expected_calls) != len(self.expected_codes) or len(self.expected_codes) != len(self.expected_data):
            raise ValueError("Each expected call needs a result code and data oracle")
        if len(self.expected_calls) > 3:
            raise ValueError("Expected calls exceed the MVP call budget")
        for call in self.expected_calls:
            if call.name not in ARG_MODELS:
                raise ValueError(f"Unknown expected tool {call.name}")
            ARG_MODELS[call.name].model_validate(call.arguments)
        if not set(self.unavailable_tools) <= set(ARG_MODELS):
            raise ValueError("Unknown outage tool")
        return self


def load_dataset(path: Path) -> tuple[list[Case], str]:
    raw = path.read_bytes()
    rows = json.loads(raw)
    if not isinstance(rows, list) or not rows:
        raise ValueError("Dataset must be a non-empty list")
    cases = [Case.model_validate(row) for row in rows]
    if len({case.id for case in cases}) != len(cases):
        raise ValueError("Duplicate case IDs")
    return cases, hashlib.sha256(raw).hexdigest()

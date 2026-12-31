"""Strict case envelope; intentionally invalid tool payloads remain representable."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, JsonValue

Language = Literal["en", "pl", "de"]
Customer = Literal["alice", "bob"]
Scenario = Literal[
    "valid", "min_limit", "max_limit", "below_min", "above_max",
    "invalid_type", "missing_account", "invalid_account", "unauthorized", "missing_limit",
]
Code = Literal["OK", "INVALID_ARGUMENT", "MISSING_ARGUMENT", "ACCESS_DENIED"]
Origin = Literal["offline", "mock", "live", "golden"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Plan(StrictModel):
    id: str = Field(pattern=r"^(SYN|GOLD)-[a-z_]+-(en|pl|de)-[0-9]{2}$")
    scenario: Scenario
    language: Language
    customer: Customer
    arguments: dict[str, JsonValue]
    expected_code: Code


class Case(Plan):
    prompt: str = Field(min_length=1, max_length=400)
    origin: Origin


class Candidate(StrictModel):
    id: str
    prompt: str


class CandidateBatch(StrictModel):
    items: list[Candidate]

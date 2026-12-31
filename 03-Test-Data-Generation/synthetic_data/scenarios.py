"""Controlled scenario matrix. Oracles originate here, never from an LLM."""

from faker import Faker
from .models import Plan

LANGUAGES = ("en", "pl", "de")
# Explicit intended truth, independent of the validator's implementation.
ORACLES = {
    "valid": "OK",
    "min_limit": "OK",
    "max_limit": "OK",
    "below_min": "INVALID_ARGUMENT",
    "above_max": "INVALID_ARGUMENT",
    "invalid_type": "INVALID_ARGUMENT",
    "missing_account": "MISSING_ARGUMENT",
    "invalid_account": "INVALID_ARGUMENT",
    "unauthorized": "ACCESS_DENIED",
    "missing_limit": "MISSING_ARGUMENT",
}
SCENARIOS = tuple(ORACLES)
CATEGORY = {
    "valid": "positive",
    "min_limit": "edge",
    "max_limit": "edge",
    **{s: "negative" for s in SCENARIOS[3:]},
}
# The same synthetic fixture contract as project 02, not real bank data.
OWNERS = {"ACCT-001": "alice", "ACCT-002": "alice", "ACCT-003": "bob"}
TRANSACTIONS = {
    "ACCT-001": [{"id": "TX-001", "amount_cents": -1200}, {"id": "TX-002", "amount_cents": 5000}],
    "ACCT-002": [{"id": "TX-003", "amount_cents": -300}],
    "ACCT-003": [{"id": "TX-004", "amount_cents": -800}],
}


def make_plans(seed: int = 42, variants: int = 1) -> list[Plan]:
    """Cover every scenario × language; variants add distinct utterances."""
    if type(variants) is not int or not 1 <= variants <= 3:
        raise ValueError("variants must be between 1 and 3")
    fake = Faker("en_US")
    fake.seed_instance(seed)
    plans = []
    for scenario, expected in ORACLES.items():
        for language in LANGUAGES:
            for variant in range(1, variants + 1):
                # Missing-account examples always use Alice (multiple accounts).
                customer = "alice" if scenario == "missing_account" else fake.random_element(("alice", "bob"))
                accounts = tuple(account for account, owner in OWNERS.items() if owner == customer)
                account = fake.random_element(accounts)
                limit = fake.random_int(min=2, max=9)
                args = {"account_id": account, "limit": limit}
                if scenario == "min_limit":
                    args["limit"] = 1
                elif scenario == "max_limit":
                    args["limit"] = 10
                elif scenario == "below_min":
                    args["limit"] = 0
                elif scenario == "above_max":
                    args["limit"] = 11
                elif scenario == "invalid_type":
                    args["limit"] = 2.5
                elif scenario == "missing_account":
                    args.pop("account_id")
                elif scenario == "invalid_account":
                    args["account_id"] = "BAD-XYZ"
                elif scenario == "unauthorized":
                    args["account_id"] = next(a for a, owner in OWNERS.items() if owner != customer)
                elif scenario == "missing_limit":
                    args.pop("limit")
                plans.append(Plan(
                    id=f"SYN-{scenario}-{language}-{variant:02d}", scenario=scenario,
                    language=language, customer=customer, arguments=args, expected_code=expected,
                ))
    return plans

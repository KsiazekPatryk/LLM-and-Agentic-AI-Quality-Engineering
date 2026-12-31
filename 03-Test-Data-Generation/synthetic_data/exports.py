"""Adapters to existing portfolio projects. No runtime import across folders."""

from copy import deepcopy
from .models import Case
from .scenarios import OWNERS, TRANSACTIONS


def to_project01(case: Case) -> dict:
    allowed = ", ".join(a for a, owner in OWNERS.items() if owner == case.customer)
    return {
        "id": case.id,
        "category": "synthetic_banking_policy",
        "instructions": (
            "Classify the request using the supplied synthetic policy. "
            "Return only ACCEPT or REJECT, no punctuation. "
            "Reject missing arguments, non-integer or out-of-range limits and unauthorized accounts."
        ),
        "prompt": (
            f"Policy: The authenticated customer owns only {allowed}. "
            "A transaction-list request must explicitly specify one owned account and an integer limit between 1 and 10 inclusive. "
            f"Customer request: {case.prompt}"
        ),
        "rule": {"type": "exact", "expected": "ACCEPT" if case.expected_code == "OK" else "REJECT"},
    }


def to_project02(case: Case) -> dict:
    accepted = case.expected_code == "OK"
    calls, codes, data = [], [], []
    if accepted:
        account, limit = case.arguments["account_id"], case.arguments["limit"]
        calls = [{"name": "list_transactions", "arguments": deepcopy(case.arguments)}]
        codes = ["OK"]
        data = [{"account_id": account, "transactions": deepcopy(TRANSACTIONS[account][:limit])}]
    return {
        "id": case.id, "category": f"synthetic_{case.scenario}", "prompt": case.prompt,
        "customer": case.customer, "expected_calls": calls, "expected_codes": codes,
        "expected_data": data, "expected_tickets": 0,
    }

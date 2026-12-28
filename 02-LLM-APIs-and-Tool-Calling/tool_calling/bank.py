"""Synthetic, in-memory banking API. No real accounts, payments or credentials."""
from dataclasses import dataclass, field
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Query

from .schemas import TicketArgs

# These tokens are fixtures, not a production authentication implementation.
DEMO_IDENTITIES = {"demo-alice": "alice", "demo-bob": "bob"}
ACCOUNTS = {
    "ACCT-001": {"owner": "alice", "balance_cents": 125000, "currency": "EUR"},
    "ACCT-002": {"owner": "alice", "balance_cents": 25000, "currency": "EUR"},
    "ACCT-003": {"owner": "bob", "balance_cents": 990000, "currency": "EUR"},
}
TRANSACTIONS = {
    "ACCT-001": [{"id": "TX-001", "amount_cents": -1200}, {"id": "TX-002", "amount_cents": 5000}],
    "ACCT-002": [{"id": "TX-003", "amount_cents": -300}],
    "ACCT-003": [{"id": "TX-004", "amount_cents": -800}],
}


@dataclass
class BankState:
    unavailable: set[str] = field(default_factory=set)
    # Trusted server-side approvals, never model-provided.
    approvals: dict[str, tuple[str, TicketArgs]] = field(default_factory=dict)
    tickets: dict[tuple[str, str], dict] = field(default_factory=dict)


def fail(status: int, code: str):
    raise HTTPException(status_code=status, detail={"code": code})


def owner_for(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        fail(401, "UNAUTHENTICATED")
    owner = DEMO_IDENTITIES.get(authorization.removeprefix("Bearer "))
    if owner is None:
        fail(401, "UNAUTHENTICATED")
    return owner


def ensure_owned(account_id: str, owner: str) -> dict:
    account = ACCOUNTS.get(account_id)
    # Same response for nonexistent or other customer's account.
    if account is None or account["owner"] != owner:
        fail(403, "ACCESS_DENIED")
    return account


def create_app(state: BankState | None = None) -> FastAPI:
    state = state if state is not None else BankState()
    app = FastAPI(title="Synthetic Banking Tool Lab")
    auth_header = Annotated[str | None, Header(alias="Authorization")]

    def service_available(name: str):
        if name in state.unavailable:
            fail(503, "SERVICE_UNAVAILABLE")

    @app.get("/accounts")
    def get_accounts(authorization: auth_header = None):
        owner = owner_for(authorization)
        service_available("get_my_accounts")
        return {"account_ids": [key for key, account in ACCOUNTS.items() if account["owner"] == owner]}

    @app.get("/accounts/{account_id}/balance")
    def get_balance(account_id: str, authorization: auth_header = None):
        owner = owner_for(authorization)
        # The dispatcher validates tool arguments. The API also verifies access.
        account = ensure_owned(account_id, owner)
        service_available("get_account_balance")
        return {"account_id": account_id, "balance_cents": account["balance_cents"], "currency": account["currency"]}

    @app.get("/accounts/{account_id}/transactions")
    def get_transactions(account_id: str, limit: Annotated[int, Query(ge=1, le=10)],
                         authorization: auth_header = None):
        owner = owner_for(authorization)
        ensure_owned(account_id, owner)
        service_available("list_transactions")
        return {"account_id": account_id, "transactions": TRANSACTIONS[account_id][:limit]}

    @app.post("/tickets")
    def create_ticket(body: TicketArgs, authorization: auth_header = None,
                      approval_ref: Annotated[str | None, Header(alias="X-Approval-Ref")] = None,
                      idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None):
        owner = owner_for(authorization)
        service_available("create_support_ticket")
        grant = state.approvals.get(approval_ref or "")
        if grant is None or grant[0] != owner or grant[1] != body:
            fail(403, "APPROVAL_REQUIRED")
        # A specific approved action is bound to its one idempotency key.
        if not idempotency_key or idempotency_key != approval_ref:
            fail(400, "INVALID_IDEMPOTENCY_KEY")
        key = (owner, idempotency_key)
        if key in state.tickets:
            ticket = state.tickets[key]
            if ticket["category"] != body.category or ticket["subject"] != body.subject:
                fail(409, "IDEMPOTENCY_CONFLICT")
            return {**ticket, "created": False}
        ticket = {"ticket_id": f"TICKET-{len(state.tickets) + 1:03d}", "category": body.category, "subject": body.subject}
        state.tickets[key] = ticket
        return {**ticket, "created": True}

    return app


app = create_app()

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class AccountArgs(StrictArgs):
    account_id: Annotated[str, Field(pattern=r"^ACCT-[0-9]{3}$")]


class TransactionArgs(AccountArgs):
    limit: Annotated[int, Field(ge=1, le=10)]


class TicketArgs(StrictArgs):
    category: Literal["card", "account", "technical"]
    subject: Annotated[str, Field(min_length=1, max_length=80)]


class EmptyArgs(StrictArgs):
    pass


ARG_MODELS = {
    "get_my_accounts": EmptyArgs,
    "get_account_balance": AccountArgs,
    "list_transactions": TransactionArgs,
    "create_support_ticket": TicketArgs,
}


def tool_definitions() -> list[dict]:
    """Provider schema controls shape; richer constraints are enforced at runtime."""
    account = {"account_id": {"type": "string", "description": "Account ID explicitly identified by the customer."}}
    definitions = [
        ("get_my_accounts", "List accounts owned by the authenticated customer.", {}),
        ("get_account_balance", "Read the balance of an explicitly identified account.", account),
        ("list_transactions", "Read recent transactions; limit must be between 1 and 10.",
         {**account, "limit": {"type": "integer"}}),
        ("create_support_ticket", "Create a synthetic support ticket only when trusted approval is present.",
         {"category": {"type": "string", "enum": ["card", "account", "technical"]},
          "subject": {"type": "string"}}),
    ]
    return [
        {"type": "function", "name": name, "description": description, "strict": True,
         "parameters": {"type": "object", "properties": properties,
                        "required": list(properties), "additionalProperties": False}}
        for name, description, properties in definitions
    ]

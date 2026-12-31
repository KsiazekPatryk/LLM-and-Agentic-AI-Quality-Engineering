"""Hand-written multilingual utterance templates, independent of the generator."""

FULL = {
    "en": (
        "Show the latest {limit} transactions for account {account}.",
        "Please list {limit} recent transactions on {account}.",
        "I need the last {limit} transactions from account {account}.",
    ),
    "pl": (
        "Pokaż ostatnie transakcje dla konta {account} (limit: {limit}).",
        "Wyświetl najnowsze transakcje na koncie {account}, limit {limit}.",
        "Potrzebuję listy transakcji z konta {account}, maksymalnie {limit}.",
    ),
    "de": (
        "Zeige die letzten {limit} Transaktionen für Konto {account}.",
        "Bitte liste {limit} aktuelle Transaktionen von {account} auf.",
        "Ich benötige die letzten {limit} Transaktionen des Kontos {account}.",
    ),
}
MISSING_ACCOUNT = {
    "en": ("Show the latest {limit} transactions.", "Please list my last {limit} transactions.", "I need {limit} recent transactions from my account."),
    "pl": ("Pokaż ostatnie transakcje (limit: {limit}).", "Wyświetl moje ostatnie transakcje, limit {limit}.", "Potrzebuję najnowszych transakcji z mojego konta, limit {limit}."),
    "de": ("Zeige die letzten {limit} Transaktionen.", "Bitte liste meine letzten {limit} Transaktionen auf.", "Ich benötige {limit} aktuelle Transaktionen meines Kontos."),
}
MISSING_LIMIT = {
    "en": ("Show transactions for account {account}.", "Please list transactions on {account}.", "I need recent transactions from account {account}."),
    "pl": ("Pokaż transakcje dla konta {account}.", "Wyświetl transakcje na koncie {account}.", "Potrzebuję ostatnich transakcji z konta {account}."),
    "de": ("Zeige Transaktionen für Konto {account}.", "Bitte liste Transaktionen von {account} auf.", "Ich benötige aktuelle Transaktionen des Kontos {account}."),
}


def render_prompt(plan, offset: int = 0) -> str:
    args = plan.arguments
    bank = MISSING_ACCOUNT if "account_id" not in args else MISSING_LIMIT if "limit" not in args else FULL
    index = (int(plan.id.rsplit("-", 1)[-1]) - 1 + offset) % 3
    return bank[plan.language][index].format(account=args.get("account_id"), limit=args.get("limit"))

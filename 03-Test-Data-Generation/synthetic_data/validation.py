"""Validate the envelope, independent business rules, prompt fidelity and duplicates."""

from collections import Counter
from dataclasses import dataclass, field
import re
import unicodedata
from pydantic import ValidationError

from .models import Candidate, Case, Plan
from .scenarios import ORACLES, OWNERS

ACCOUNT_TOKEN = re.compile(r"\b[A-Z]{2,}-[A-Z0-9]{3,}\b", re.IGNORECASE)
NUMBER_TOKEN = re.compile(r"(?<![\w])[-+]?\d+(?:[.,]\d+)?(?![\w])")
INTENT = {
    "en": re.compile(r"\btransactions?\b", re.I),
    "pl": re.compile(r"\btransakc\w*\b", re.I),
    "de": re.compile(r"\btransaktion\w*\b", re.I),
}


def business_code(arguments: dict, customer: str) -> str:
    """Independent tool-contract validator; reject wrong types, including bool."""
    if set(arguments) - {"account_id", "limit"}:
        return "INVALID_ARGUMENT"
    if not {"account_id", "limit"} <= set(arguments):
        return "MISSING_ARGUMENT"
    account, limit = arguments["account_id"], arguments["limit"]
    if (type(account) is not str or re.fullmatch(r"ACCT-[0-9]{3}", account) is None
            or type(limit) is not int or not 1 <= limit <= 10):
        return "INVALID_ARGUMENT"
    if OWNERS.get(account) != customer:
        return "ACCESS_DENIED"
    return "OK"


def normalize_prompt(prompt: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", prompt).casefold().split())


def prompt_fingerprint(case: Case) -> tuple[str, str, str]:
    # Same prompt under distinct trusted identities is a different test.
    return case.language, case.customer, normalize_prompt(case.prompt)


def check_scenario(case: Case) -> bool:
    args = case.arguments
    actual = business_code(args, case.customer)
    limit = args.get("limit")
    shape = {
        "valid": type(limit) is int and 2 <= limit <= 9 and actual == "OK",
        "min_limit": type(limit) is int and limit == 1 and actual == "OK",
        "max_limit": type(limit) is int and limit == 10 and actual == "OK",
        "below_min": type(limit) is int and limit == 0,
        "above_max": type(limit) is int and limit == 11,
        "invalid_type": type(limit) is float and limit == 2.5,
        "missing_account": "account_id" not in args and set(args) == {"limit"}
            and type(limit) is int and 1 <= limit <= 10 and case.customer == "alice",
        "invalid_account": args.get("account_id") == "BAD-XYZ",
        "unauthorized": actual == "ACCESS_DENIED",
        "missing_limit": "limit" not in args and set(args) == {"account_id"}
            and type(args.get("account_id")) is str and OWNERS.get(args["account_id"]) == case.customer,
    }
    # For single-fault negative cases, the other argument must be valid.
    if case.scenario in {"below_min", "above_max", "invalid_type"}:
        account = args.get("account_id")
        if type(account) is not str or OWNERS.get(account) != case.customer or set(args) != {"account_id", "limit"}:
            return False
    if case.scenario == "invalid_account":
        if type(limit) is not int or not 1 <= limit <= 10 or set(args) != {"account_id", "limit"}:
            return False
    return shape[case.scenario] and actual == ORACLES[case.scenario]


def check_case(case: Case) -> list[str]:
    issues = []
    if case.id.split("-")[1:3] != [case.scenario, case.language]:
        issues.append("id_metadata_mismatch")
    if case.expected_code != ORACLES[case.scenario] or case.expected_code != business_code(case.arguments, case.customer):
        issues.append("oracle_mismatch")
    if not check_scenario(case):
        issues.append("scenario_mismatch")
    prompt = case.prompt.strip()
    if not prompt or prompt != case.prompt or "\n" in prompt or "\r" in prompt:
        issues.append("invalid_prompt")
    if not INTENT[case.language].search(prompt):
        issues.append("language_intent_proxy_mismatch")
    accounts = ACCOUNT_TOKEN.findall(prompt)
    expected_account = case.arguments.get("account_id")
    desired_accounts = [] if "account_id" not in case.arguments else [expected_account]
    if accounts != desired_accounts:
        issues.append("account_fidelity")
    without_accounts = ACCOUNT_TOKEN.sub(" ", prompt)
    numbers = NUMBER_TOKEN.findall(without_accounts)
    desired_numbers = [] if "limit" not in case.arguments else [str(case.arguments["limit"])]
    if numbers != desired_numbers:
        issues.append("limit_fidelity")
    return issues


@dataclass
class Review:
    id: str
    raw: object
    case: Case | None = None
    issues: list[str] = field(default_factory=list)

    @property
    def accepted(self) -> bool:
        return self.case is not None and not self.issues

    def record(self) -> dict:
        return {"id": self.id, "issues": self.issues, "raw": self.raw}


def _id_of(raw: object) -> str:
    value = raw.get("id") if isinstance(raw, dict) else None
    return value if isinstance(value, str) else "<missing-id>"


def _check_prompt_duplicates(reviews: list[Review]) -> None:
    # Only independently valid rows are candidates for the clean set.
    eligible = [r for r in reviews if r.accepted]
    counts = Counter(prompt_fingerprint(r.case) for r in eligible)
    for r in eligible:
        if counts[prompt_fingerprint(r.case)] > 1:
            r.issues.append("duplicate_prompt")


def review_generated(plans: list[Plan], rows: list[dict], origin: str) -> list[Review]:
    by_id = {p.id: p for p in plans}
    if len(by_id) != len(plans):
        raise ValueError("Duplicate plan IDs")
    counts = Counter(_id_of(row) for row in rows)
    reviews = []
    for raw in rows:
        key = _id_of(raw)
        review = Review(id=key, raw=raw)
        reviews.append(review)
        if counts[key] > 1 and key != "<missing-id>":
            review.issues.append("duplicate_id")
        if key not in by_id:
            review.issues.append("unexpected_id")
        try:
            candidate = Candidate.model_validate(raw)
            if key in by_id:
                review.case = Case.model_validate({
                    **by_id[key].model_dump(mode="json"),
                    "prompt": candidate.prompt, "origin": origin,
                })
                review.issues.extend(check_case(review.case))
        except ValidationError:
            review.issues.append("schema_invalid")
    for plan in plans:
        if not counts[plan.id]:
            reviews.append(Review(plan.id, None, issues=["missing_candidate"]))
    _check_prompt_duplicates(reviews)
    return reviews


def review_dataset(rows: list[dict]) -> list[Review]:
    """Independently check previously stored canonical cases."""
    counts = Counter(_id_of(row) for row in rows)
    reviews = []
    for raw in rows:
        key = _id_of(raw)
        review = Review(key, raw)
        if counts[key] > 1 and key != "<missing-id>":
            review.issues.append("duplicate_id")
        try:
            review.case = Case.model_validate(raw)
            review.issues.extend(check_case(review.case))
        except ValidationError:
            review.issues.append("schema_invalid")
        reviews.append(review)
    _check_prompt_duplicates(reviews)
    return reviews

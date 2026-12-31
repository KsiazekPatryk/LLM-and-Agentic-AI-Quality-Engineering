import copy
import pytest

from synthetic_data.models import Case
from synthetic_data.providers import OfflineProvider
from synthetic_data.validation import review_generated, review_dataset, check_case
from synthetic_data.metrics import summarize
from synthetic_data.pipeline import load_gates


def canonical(plans):
    return [r.case.model_dump(mode="json") for r in review_generated(
        plans, OfflineProvider().generate(plans).rows, "offline"
    ) if r.accepted]


def test_intentionally_invalid_business_payloads_are_valid_test_cases(plans):
    all_cases = canonical(plans)
    assert len(all_cases) == 30
    assert sum(c["expected_code"] != "OK" for c in all_cases) == 21
    assert all(not check_case(Case.model_validate(c)) for c in all_cases)


@pytest.mark.parametrize("change,issue", [
    ({"prompt":""}, "schema_invalid"),
    ({"prompt": "Please list 999 transactions on ACCT-999."}, "account_fidelity"),
    ({"prompt": "Show transactions on ACCT-001."}, "limit_fidelity"),
    ({"prompt":"Completely unrelated text"}, "language_intent_proxy_mismatch"),
    ({"expected_code":"ACCESS_DENIED"}, "oracle_mismatch"),
    ({"scenario":"below_min"}, "scenario_mismatch"),
    ({"arguments":{"account_id":"ACCT-001","limit":True}}, "oracle_mismatch"),
    ({"unwanted_field":True}, "schema_invalid"),
])
def test_corrupt_dataset_rows_are_rejected(plans, change, issue):
    row = canonical(plans)[0]
    reviews = review_dataset([{**row, **change}])
    assert not reviews[0].accepted and issue in reviews[0].issues


def test_unknown_missing_duplicate_and_extra_fields(plans):
    rows = OfflineProvider().generate(plans).rows
    missing_id = rows.pop(0)["id"]
    duplicate_id = rows[0]["id"]
    rows.append(copy.deepcopy(rows[0]))
    rows.append({"id":"INVENTED","prompt":"invented"})
    rows[1]["unexpected"] = True
    reviews = review_generated(plans, rows, "mock")
    assert any(r.id == missing_id and "missing_candidate" in r.issues for r in reviews)
    assert sum("duplicate_id" in r.issues for r in reviews if r.id == duplicate_id) == 2
    assert any("unexpected_id" in r.issues for r in reviews)
    assert any("schema_invalid" in r.issues for r in reviews)
    assert not summarize(reviews, load_gates())["gate_passed"]


def test_duplicate_ids_reject_all_copies(plans):
    row = canonical(plans)[0]
    reviews = review_dataset([row, row])
    assert all("duplicate_id" in r.issues and not r.accepted for r in reviews)


def test_normalized_prompt_duplicates(plans):
    row = canonical(plans)[0]
    another = copy.deepcopy(row)
    another["id"] = row["id"][:-2] + "02"
    another["prompt"] = row["prompt"].replace(" ", "  ", 1)
    reviews = review_dataset([row, another])
    assert all("duplicate_prompt" in r.issues and not r.accepted for r in reviews)


def test_invalid_candidate_cannot_override_oracle(plans):
    row = OfflineProvider().generate(plans).rows[0]
    row["expected_code"] = "ACCESS_DENIED"
    reviews = review_generated(plans[:1], [row], "mock")
    assert reviews[0].issues == ["schema_invalid"]


def test_empty_dataset_fails_gate():
    report = summarize(review_dataset([]), load_gates())
    assert not report["gate_passed"]
    assert report["dataset_coverage"] == 0
    assert report["semantic_diversity_proxy"] is None

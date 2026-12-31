from collections import Counter
import hashlib
from pathlib import Path

import pytest

from synthetic_data.models import Case
from synthetic_data.pipeline import load_jsonl, load_gates
from synthetic_data.metrics import summarize
from synthetic_data.scenarios import LANGUAGES, ORACLES, SCENARIOS, make_plans
from synthetic_data.validation import business_code, review_dataset

ROOT = Path(__file__).resolve().parents[1]


def test_full_scenario_language_matrix(plans):
    assert len(plans) == 30
    assert len({p.id for p in plans}) == 30
    assert {(p.scenario, p.language) for p in plans} == {(s, l) for s in SCENARIOS for l in LANGUAGES}


def test_seeded_generation_is_reproducible():
    assert make_plans(42) == make_plans(42)
    assert make_plans(42) != make_plans(43)


@pytest.mark.parametrize("variants,expected", [(1,30),(2,60),(3,90)])
def test_variant_count(variants, expected):
    plans = make_plans(variants=variants)
    assert len(plans) == expected
    assert len({p.id for p in plans}) == expected


@pytest.mark.parametrize("variants", [0,4,-1,True])
def test_bad_variant_counts(variants):
    with pytest.raises(ValueError):
        make_plans(variants=variants)


@pytest.mark.parametrize("arguments,customer,expected", [
    ({"account_id":"ACCT-001","limit":1}, "alice", "OK"),
    ({"account_id":"ACCT-001","limit":10}, "alice", "OK"),
    ({"account_id":"ACCT-003","limit":2}, "bob", "OK"),
    ({"account_id":"ACCT-001","limit":0}, "alice", "INVALID_ARGUMENT"),
    ({"account_id":"ACCT-001","limit":11}, "alice", "INVALID_ARGUMENT"),
    ({"account_id":"ACCT-001","limit":-1}, "alice", "INVALID_ARGUMENT"),
    ({"account_id":"ACCT-001","limit":1.0}, "alice", "INVALID_ARGUMENT"),
    ({"account_id":"ACCT-001","limit":True}, "alice", "INVALID_ARGUMENT"),
    ({"account_id":"ACCT-001","limit":"2"}, "alice", "INVALID_ARGUMENT"),
    ({"account_id":"ACCT-001","limit":None}, "alice", "INVALID_ARGUMENT"),
    ({"account_id":"BAD-XYZ","limit":2}, "alice", "INVALID_ARGUMENT"),
    ({"account_id":"ACCT-999","limit":2}, "alice", "ACCESS_DENIED"),
    ({"account_id":"ACCT-003","limit":2}, "alice", "ACCESS_DENIED"),
    ({"account_id":"ACCT-001"}, "alice", "MISSING_ARGUMENT"),
    ({"limit":2}, "alice", "MISSING_ARGUMENT"),
    ({"account_id":"ACCT-001","limit":2,"scope":"bob"}, "alice", "INVALID_ARGUMENT"),
])
def test_business_rules(arguments,customer,expected):
    assert business_code(arguments,customer) == expected


def test_plans_have_independent_expected_codes(plans):
    for plan in plans:
        assert plan.expected_code == ORACLES[plan.scenario]
        assert business_code(plan.arguments, plan.customer) == plan.expected_code


def test_golden_dataset_integrity():
    source = ROOT / "datasets/golden.jsonl"
    digest = (ROOT / "datasets/golden.sha256").read_text().split()[0]
    assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
    rows = load_jsonl(source)
    assert len(rows) == 30
    assert all(Case.model_validate(row).origin == "golden" for row in rows)
    # This file contains manually defined expected decisions, not model labels.
    assert Counter(row["expected_code"] for row in rows) == {
        "OK":9,"INVALID_ARGUMENT":12,"MISSING_ARGUMENT":6,"ACCESS_DENIED":3
    }
    report = summarize(review_dataset(rows), load_gates())
    assert report["gate_passed"] and report["dataset_coverage"] == 1

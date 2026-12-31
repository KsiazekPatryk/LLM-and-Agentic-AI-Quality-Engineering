import json
from pathlib import Path
import subprocess
import sys

import pytest

from synthetic_data.pipeline import generate, load_jsonl, validate_existing, csv_safe
from synthetic_data.providers import OfflineProvider, MockProvider

ROOT = Path(__file__).resolve().parents[1]


def test_offline_generates_outputs_and_full_coverage(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    out = tmp_path / "offline"
    report = generate(OfflineProvider(), out)
    assert report["gate_passed"]
    assert report["accepted_records"] == 30
    assert report["dataset_coverage"] == report["data_validity"] == 1
    assert report["duplicate_rate"] == 0
    assert report["generation"]["api_calls"] == 0
    assert 0 <= report["semantic_diversity_proxy"] <= 1
    assert len(load_jsonl(out / "validated.jsonl")) == 30
    assert load_jsonl(out / "rejected.jsonl") == []
    for filename in ("raw.jsonl","plans.jsonl","validated.csv","quality_report.json",
                     "project01_dataset.json","project02_dataset.json"):
        assert (out / filename).is_file()
    assert json.loads((out / "quality_report.json").read_text()) == report


def test_offline_reproducible_artifacts(tmp_path):
    a, b = tmp_path/"a", tmp_path/"b"
    report_a = generate(OfflineProvider(), a, seed=7, variants=3)
    report_b = generate(OfflineProvider(), b, seed=7, variants=3)
    assert report_a == report_b
    assert report_a["accepted_records"] == 90
    assert report_a["gate_passed"]
    assert (a/"validated.jsonl").read_bytes() == (b/"validated.jsonl").read_bytes()


def test_mock_stable_without_key(tmp_path):
    report = generate(MockProvider("stable"), tmp_path/"stable")
    assert report["gate_passed"]
    assert report["generation"]["api_calls"] == 0


def test_faulty_mock_fails_and_quarantines(tmp_path):
    out = tmp_path/"faulty"
    report = generate(MockProvider("faulty"), out)
    assert not report["gate_passed"]
    assert report["rejected_records"] > 0
    assert report["duplicate_rate"] > 0
    assert report["dataset_coverage"] < 1
    assert report["issue_counts"]["missing_candidate"] == 1
    assert not (out/"project01_dataset.json").exists()
    assert not (out/"project02_dataset.json").exists()
    assert len(load_jsonl(out/"rejected.jsonl")) == report["rejected_records"]


def test_refuse_overwrite_before_provider_call(tmp_path):
    class Spy:
        origin = "mock"
        def generate(self, plans):
            raise AssertionError("Should not be called")
    with pytest.raises(FileExistsError):
        generate(Spy(), tmp_path)


def test_validate_golden(tmp_path):
    report = validate_existing(ROOT/"datasets/golden.jsonl", tmp_path/"checked")
    assert report["gate_passed"]
    assert report["generation"]["api_calls"] == 0


def test_invalid_jsonl_fails_without_output(tmp_path):
    path = tmp_path/"invalid.jsonl"
    path.write_text('{"limit":NaN}\n')
    with pytest.raises(ValueError, match="line 1"):
        validate_existing(path, tmp_path/"out")
    assert not (tmp_path/"out").exists()


@pytest.mark.parametrize("text,expected",[("=SUM(1,2)","'=SUM(1,2)"),("Show transactions","Show transactions"),(" -2","' -2")])
def test_csv_formula_prevention(text,expected):
    assert csv_safe(text) == expected


def test_cli_default_offline(tmp_path, monkeypatch):
    monkeypatch.setenv("GENERATION_MODE", "offline")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    proc = subprocess.run([sys.executable,"-m","synthetic_data","generate","--out",str(tmp_path/"out")],
                          cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "PASS" in proc.stdout


def test_cli_faulty_mock_exit_2(tmp_path):
    proc = subprocess.run([sys.executable,"-m","synthetic_data","generate","--mode","mock","--mock-profile",
                          "faulty","--out",str(tmp_path/"out")],cwd=ROOT,capture_output=True,text=True)
    assert proc.returncode == 2
    assert "FAIL" in proc.stdout


def test_cli_never_implicitly_runs_live(tmp_path, monkeypatch):
    monkeypatch.setenv("GENERATION_MODE","live")
    proc = subprocess.run([sys.executable,"-m","synthetic_data","generate","--out",str(tmp_path/"out")],
                          cwd=ROOT,capture_output=True,text=True)
    assert proc.returncode == 1 and "explicit --mode live" in proc.stderr


def test_cli_live_missing_key(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY","")
    proc = subprocess.run([sys.executable,"-m","synthetic_data","generate","--mode","live","--model","example-model",
                          "--out",str(tmp_path/"out")],cwd=ROOT,capture_output=True,text=True)
    assert proc.returncode == 1 and "OPENAI_API_KEY" in proc.stderr


def test_duplicate_json_keys_are_rejected(tmp_path):
    p = tmp_path/"ambiguous.jsonl"
    p.write_text('{"limit":1,"limit":10}\n')
    with pytest.raises(ValueError,match="Duplicate JSON key"):
        load_jsonl(p)


def test_cli_main_validate_and_invalid_config(tmp_path, monkeypatch):
    from synthetic_data.__main__ import main
    monkeypatch.setenv("GENERATION_MODE","offline")
    assert main(["validate","--dataset",str(ROOT/"datasets/golden.jsonl"),"--out",str(tmp_path/"valid")]) == 0
    monkeypatch.setenv("GENERATION_MODE","unknown")
    assert main(["generate","--out",str(tmp_path/"bad")]) == 1
    assert main(["generate","--mode","mock","--out",str(tmp_path/"mock")]) == 0
    assert main(["generate","--mode","offline","--out",str(tmp_path/"offline")]) == 0
    assert main(["generate","--mode","offline","--out",str(tmp_path/"offline")]) == 1


def test_revalidation_of_live_origin_marks_human_review(tmp_path):
    rows = load_jsonl(ROOT/"datasets/golden.jsonl")
    for row in rows:
        row["origin"] = "live"
    from synthetic_data.pipeline import write_jsonl
    source = tmp_path/"live.jsonl"
    write_jsonl(source, rows)
    report = validate_existing(source,tmp_path/"revalidated")
    assert report["gate_passed"] and report["human_review_required"]

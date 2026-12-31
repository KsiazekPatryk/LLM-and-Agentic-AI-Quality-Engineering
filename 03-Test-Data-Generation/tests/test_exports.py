"""Check standalone export contracts; exercise actual siblings when present."""

import json
from pathlib import Path
import subprocess
import sys
import pytest

from synthetic_data.exports import to_project01, to_project02
from synthetic_data.pipeline import generate
from synthetic_data.providers import OfflineProvider
from synthetic_data.validation import review_generated

ROOT=Path(__file__).resolve().parents[1]


def test_export_contracts(plans):
    cases = [r.case for r in review_generated(plans,OfflineProvider().generate(plans).rows,"offline")]
    one = [to_project01(c) for c in cases]
    two = [to_project02(c) for c in cases]
    assert len(one) == len(two) == 30
    assert {row["rule"]["expected"] for row in one} == {"ACCEPT","REJECT"}
    assert sum(bool(row["expected_calls"]) for row in two) == 9
    for case,row in zip(cases,two):
        assert len(row["expected_calls"]) == len(row["expected_codes"]) == len(row["expected_data"])
        assert row["expected_tickets"] == 0
        if case.expected_code == "OK":
            assert row["expected_calls"][0]["arguments"] == case.arguments
        else:
            assert not row["expected_calls"]


def test_previous_project_01_loader(tmp_path):
    sibling = ROOT.parent/"01-LLM-Behaviour-Benchmark"
    if not (sibling/"llm_benchmark/dataset.py").is_file():
        pytest.skip("Project 01 is not installed next to this standalone project")
    out = tmp_path/"out"
    generate(OfflineProvider(),out)
    run = subprocess.run([sys.executable,"-c",
        "from pathlib import Path; import sys; from llm_benchmark.dataset import load_dataset; from llm_benchmark.evaluator import evaluate; "
        "cases,digest=load_dataset(Path(sys.argv[1])); assert len(cases)==30; "
        "assert all(evaluate(c.rule['expected'],c.rule).passed for c in cases)",
        str(out/"project01_dataset.json")],cwd=sibling,capture_output=True,text=True)
    assert run.returncode == 0,run.stderr


def test_previous_project_02_loader_and_backend_results(tmp_path):
    sibling = ROOT.parent/"02-AI-Tool-Calling-Testing-Framework"
    if not (sibling/"tool_calling/dataset.py").is_file():
        pytest.skip("Project 02 is not installed next to this standalone project")
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    out = tmp_path/"out"
    generate(OfflineProvider(),out)
    script = """
import sys,json
from pathlib import Path
from tool_calling.dataset import load_dataset
from tool_calling.bank import BankState
from tool_calling.dispatcher import Dispatcher, Context, ToolCall
cases,digest=load_dataset(Path(sys.argv[1]))
assert len(cases)==30
count=0
for case in cases:
    dispatcher=Dispatcher(BankState(),Context(f"demo-{case.customer}"))
    try:
        for call,code,data in zip(case.expected_calls,case.expected_codes,case.expected_data):
            result=dispatcher.dispatch(ToolCall(call.name,json.dumps(call.arguments)))
            assert result.code==code and result.data==data, case.id
            count+=1
    finally:
        dispatcher.close()
assert count==9
"""
    run = subprocess.run([sys.executable,"-c",script,str(out/"project02_dataset.json")],
                          cwd=sibling,capture_output=True,text=True)
    assert run.returncode == 0,run.stderr

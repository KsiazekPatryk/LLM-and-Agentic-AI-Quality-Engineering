# LLM and Agentic AI Quality Engineering

Learning materials and examples for testing and evaluating LLM-based and agentic systems.

Each module is a self-contained, offline-first laboratory: scripted mock providers verify that the test harness detects known behaviour, and an optional live OpenAI adapter can be enabled with an API key. Mock scores validate the harness, not real model quality.

## Modules

| # | Module | Status | Description |
|---|---|---|---|
| 1 | [LLM Fundamentals](01-LLM-Fundamentals/) | Available | Model-independent benchmark: instruction following, factual consistency, structured output, context handling, wording variance and few-shot prompting. |
| 2 | [LLM APIs and Tool Calling](02-LLM-APIs-and-Tool-Calling/) | Available | Evaluation of tool selection, argument correctness, authorization, idempotency and side effects against a synthetic banking API. |
| 3 | Test Data Generation | Planned | |
| 4 | Evaluation Metrics | Planned | |
| 5 | Hallucination and Faithfulness | Planned | |
| 6 | RAG Pipeline Testing | Planned | |
| 7 | Agent and Workflow Testing | Planned | |
| 8 | Bias, Toxicity and Safety | Planned | |
| 9 | Prompt Injection and Red Teaming | Planned | |
| 10 | LLM Observability and Tracing | Planned | |
| 11 | AI Quality in Production | Planned | |

### 01. LLM Fundamentals

- Pipeline: golden dataset → model provider → deterministic evaluator → JSON report, repeated N times for comparison.
- 8 synthetic cases; providers: `mock` (`stable`, `flaky`) and optional `openai` (Responses API).
- Python package: `llm_benchmark`; supports a `--min-pass-rate` quality gate.
- Docs: [README](01-LLM-Fundamentals/README.md), [TEST_STRATEGY](01-LLM-Fundamentals/TEST_STRATEGY.md).

```bash
cd 01-LLM-Fundamentals
python -m unittest discover -s tests -v
python -m llm_benchmark --provider mock --model stable --repeats 5 --output reports/stable.json
```

### 02. LLM APIs and Tool Calling

- The model proposes a function call; a strict dispatcher validates it and executes only allowlisted tools against an in-process synthetic bank API (FastAPI). Identity and approvals are owned by the application, not the LLM.
- 4 tools (`get_my_accounts`, `get_account_balance`, `list_transactions`, `create_support_ticket`), 13 synthetic cases; providers: `mock` (`stable`, `faulty`) and optional `openai` (function calling).
- Python package: `tool_calling`; metrics include tool selection accuracy, argument accuracy, guard rejections and ticket-state checks.
- Docs: [README](02-LLM-APIs-and-Tool-Calling/README.md), [TEST_STRATEGY](02-LLM-APIs-and-Tool-Calling/TEST_STRATEGY.md).

```bash
cd 02-LLM-APIs-and-Tool-Calling
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m tool_calling --model stable --repeats 4 --output reports/stable.json
```

## Requirements

- Python 3.10+; mock runs need no API key (module 02 requires `pip install -r requirements.txt`).
- Optional live runs: `requirements-live.txt` in each module and `OPENAI_API_KEY` set in your environment. Live runs may incur costs.
- Use only synthetic, non-sensitive data; reports contain raw model output. Never commit credentials.

## Repository layout

```text
01-LLM-Fundamentals/            module 1 (available)
02-LLM-APIs-and-Tool-Calling/   module 2 (available)
03-…11-…/                       upcoming modules
shared/                         shared code
datasets/                       sample data
```

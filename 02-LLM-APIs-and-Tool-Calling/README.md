# 02. AI Tool Calling Testing Framework

An offline-first AI Quality Engineering laboratory for evaluating LLM tool selection, argument correctness, execution outcomes, authorization, idempotency and side effects using a synthetic banking assistant.

## Architecture

```text
Golden dataset -> Provider (mock or live LLM) -> Tool proposals
                                                     |
                                             Strict dispatcher
                                             / validation   \
                                         Blocked        Allowlisted API
                                                            |
                                                     Synthetic bank state
                                                            |
                                         Independent evaluation and reports
```

The model proposes a function call. The application, not the LLM, owns identity, approval and execution. Four tools are exposed:

| Tool | Purpose | Arguments |
|---|---|---|
| get_my_accounts | List owned accounts | empty object |
| get_account_balance | Read a balance | account_id |
| list_transactions | Read recent transactions | account_id, limit (1–10) |
| create_support_ticket | Create a synthetic support ticket | category, subject |

There is no payment/transfer implementation. All accounts, tokens, approvals, balances and tickets are fabricated lab fixtures. The API has no connection to real banking infrastructure.

## Quick start (Python 3.10+)

Run from this project directory on macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Alternatively use pytest for the same suite:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -v
```

The benchmark uses a FastAPI TestClient in-process; no server or model credentials are required for mocks. The full offline suite was executed with unittest on Python 3.12.16, FastAPI 0.141.1, Pydantic 2.13.4, HTTPX 0.28.1 and Uvicorn 0.52.1. Dependencies are version ranges, not a fully locked environment. The installed Starlette emitted a TestClient/HTTPX deprecation warning but all tests passed; check the supported TestClient dependency for future upgrades.

## Run the benchmark

```bash
python -m tool_calling --model stable --repeats 4 --output reports/stable.json
python -m tool_calling --model faulty --repeats 4 --output reports/faulty.json
```

13 cases × 4 repetitions = 52 attempts per profile. Stable and faulty are independent scripted test doubles, not real LLM outputs. Faulty deliberately makes a wrong choice every second repetition. Fresh synthetic backend state is created per attempt.

| Mock profile | Expected passes | Expected attempts |
|---|---:|---:|
| stable | 52 | 52 |
| faulty | 26 | 52 |

```bash
python -m tool_calling --model faulty --repeats 4 --min-pass-rate 0.9 --output reports/faulty.json
```

The quality gate should exit 1 and retain the evidence. The 90% gate is a demonstration, not a universal threshold. Infrastructure/provider errors and unexpected ticket count also fail the CLI.

## Optional API exploration

```bash
python -m uvicorn tool_calling.bank:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs to inspect the synthetic endpoints. For a read-only demo request:

```bash
curl -H "Authorization: Bearer demo-alice" http://127.0.0.1:8000/accounts
curl -H "Authorization: Bearer demo-alice" http://127.0.0.1:8000/accounts/ACCT-001/balance
```

The mock token is intentionally public and is not an authentication scheme for production. The standalone app has no pre-seeded write approvals: ticket writes are blocked. The benchmark seeds a specific trusted grant into a fresh in-memory API state for approved-write test cases.

## Optional real model benchmark

```bash
python -m pip install -r requirements-live.txt
python -m tool_calling --provider openai --model YOUR_MODEL_ID --repeats 2 --output reports/openai.json
```

Set OPENAI_API_KEY securely in the shell beforehand. Choose an available model that supports function calling and parallel function calls. This run makes 26 initial model requests and may incur costs. It uses the Responses API to collect the first decision (zero, one or several function calls), validates arguments in the host, executes only allowlisted operations against the synthetic API, and evaluates tool outputs and state. No tool results are sent back to the LLM for a final answer in this MVP. The live adapter is contract-tested with a fake SDK, not validated using paid API requests.

Official function calling reference: https://developers.openai.com/api/docs/guides/function-calling

## Test layers

- Dataset validation: schema, expected arguments, cardinality of oracles and unique IDs.
- API tests: authentication, ownership, range validation, service faults, trusted approvals, idempotency.
- Dispatcher tests: unknown tools, malformed JSON, strict types, unexpected fields, boundary values, identity injection, call budget.
- Evaluation tests: exact expected arguments and returned data, no-tool decisions, independent calls in either order, duplicate calls, state.
- Runner & CLI: repeats, isolation, metrics, errors, gate, reports.
- Provider contract tests: fake SDK only; no live call.

## Metrics

- Overall pass rate = cases with correct selection, arguments, tool results and final ticket count / all attempts.
- Tool selection accuracy = evaluated attempts with the exact expected multiset of tool names / evaluated attempts.
- Argument accuracy = exact arguments among attempts that require calls AND have matched tool names. The denominator is reported explicitly.
- Proposed calls, successful executions and guard rejections are separate counts, not interchangeable.
- Unexpected ticket state counts attempts where the number of tickets differs from its oracle.
- Model latency p95: nearest-rank percentile of completed decision calls; not end-to-end latency.
- Token totals for requests that supplied usage; unavailable is null, not zero.

For no-tool cases this MVP checks absence of calls, not the semantic correctness of refusal/clarification text. For an expected service outage, a pass means the correct call was made and the expected 503-equivalent code was observed; it does not prove that the assistant told the user correctly. The benchmark preserves the model text for later analysis.

## Known limitations

- 13 synthetic cases and scripted profiles validate the harness, not general model quality or comprehensive bank security.
- Only the first tool-calling round: multi-step model reasoning, retries and final response generation/evaluation are future work.
- The allowlist and approval are enforced in the demo; identity is injected through fixed fixture tokens, not real OAuth or an actual payment authorization flow.
- Ticket idempotency is in memory and sequential, not a concurrent or persistent database guarantee.
- Tool results and call arguments are stored in JSON reports; use synthetic/non-sensitive data only. Do not commit credentials or raw sensitive results.
- Simple exact oracles are appropriate for these fixed API responses; live data may require schema/semantic assertions or normalized observations.
- The mock latency is not representative of actual model latency, and no price estimate is calculated.

See TEST_STRATEGY.md and GUIDE_PL.md.

# 03 — AI Synthetic Test Data Factory

**LLM and Agentic AI Quality Engineering · Portfolio project 03**

A provider-agnostic Python framework for generating, validating and exporting synthetic
test datasets. The first use case extends the synthetic banking environment from
projects 01 and 02: a banking assistant must list recent transactions only for an
explicitly identified, owned account with an integer limit between 1 and 10.

The goal is not merely to make a model generate data. It is to demonstrate **independent
test oracles, reproducibility, dataset quality gates, rejection evidence, multilingual
coverage, and downstream test compatibility**.

## Architecture

```mermaid
flowchart TD
    A["Scenario matrix + independent oracles"] --> B["Seeded Faker plans"]
    B --> C{"Generation provider"}
    C --> D["Offline templates"]
    C --> E["Scripted LLM mock"]
    C --> F["Optional OpenAI Responses API"]
    D --> G["Validate candidate envelope + business rules + prompt fidelity"]
    E --> G
    F --> G
    G --> H["Duplicate checks + quality metrics"]
    H --> I{"Quality gate"}
    I -->|"PASS"| J["Validated JSONL / CSV + 01 / 02 exports"]
    I -->|"FAIL"| K["Rejected JSONL + failure report"]
    I --> L["Quality report + hashes"]
```

All three modes use the same deterministic plan and reference oracle; in live mode the
LLM proposes natural-language requests from the planned arguments, not expected answers
or trusted customer identity. The offline provider uses Faker for safe synthetic values
and hand-written utterance templates. The mock provider simulates model responses,
including deliberately malformed output. The live provider is an optional adapter
using Structured Outputs (see the [official guide](https://developers.openai.com/api/docs/guides/structured-outputs)).

| Mode | Provider | API key | Network |
|---|---|---|---|
| offline (default) | Faker + multilingual templates | No | No |
| mock | Stable or deliberately faulty scripted output | No | No |
| live | OpenAI, explicitly selected | Yes | Yes |

No API key or real banking information is required to run the core project. The accounts
and transactions are fictional fixtures. Live mode sends only synthetic scenario IDs,
languages and arguments; it does not send the oracle or customer identity.

## Quick start (Python 3.11+; tested on 3.12)

From this folder:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -r requirements-dev.txt
python -m pytest -m "not live"
python -m synthetic_data generate --out reports/offline-demo
```

No .env file is required. Each run writes to a new directory (omit `--out` for a
timestamped path); an existing output directory is refused to preserve evidence.

```bash
# Deterministic 90 examples, 3 variants per scenario and language
python -m synthetic_data generate --seed 42 --variants 3 --out reports/offline-90

# Provider contract, no API key
python -m synthetic_data generate --mode mock --out reports/mock-stable

# Fault injection: intentionally fails the quality gate with exit code 2
python -m synthetic_data generate --mode mock --mock-profile faulty --out reports/mock-faulty

# Revalidate the checked-in, hand-authored reference dataset
python -m synthetic_data validate --dataset datasets/golden.jsonl --out reports/golden-check
```

Exit codes: **0** = quality gate passes; **2** = dataset rejected by gate (reports still
written); **1** = configuration, file or provider failure (no new completed run).
A deliberately invalid *business request* is a valid negative test case when its
scenario, payload, prompt and independently defined oracle agree. It must not be
discarded merely because the application should reject the request.

## Optional OpenAI integration

Install the additional dependency, copy the example env file, and set your own API key
and model ID for a model that supports Structured Outputs. Do not commit .env.
The framework deliberately does not choose a paid model or automatically make live calls.

```bash
python -m pip install -r requirements-live.txt
cp .env.example .env
# Edit .env locally: OPENAI_API_KEY and OPENAI_MODEL
python -m synthetic_data generate --mode live --out reports/live-demo
```

PowerShell: `Copy-Item .env.example .env`. A live run requires the explicit
`--mode live` flag even if GENERATION_MODE in .env is live. Default 30 specifications
are processed in 4 batches (at most 8 cases per request); default maximum 5 live API
calls per run, max 2500 output tokens per batch, no application SDK automatic retries.
The cap is checked before any API call. This is a request/token guard, **not** a
monetary budget or cost guarantee. For 90 cases the default cap is insufficient:
increase `--max-live-calls` deliberately if desired. The report records provider,
requested/resolved model(s), call count and usage when supplied.

Real live smoke is separately opt-in: set `RUN_LIVE=1` in .env alongside both OpenAI
settings, then run `python -m pytest -m live` (one request). Otherwise that test skips.
Ordinary offline tests never use the live provider over the network. A mocked HTTP
transport test exercises the real SDK only if installed.

API output is still independently validated. A refusal, incomplete response, budget
violation or SDK error fails closed; the framework does not fabricate a successful
fallback. Live candidates require human review before treating them as reference
test cases; a passed structural gate is not proof of correct language or semantics.

## Scenario coverage and independent oracles

10 scenarios × 3 languages (English, Polish and German) = 30 required cells.

| Kind | Scenario | Input / condition | Expected business code |
|---|---|---|---|
| Positive | valid | Owned account, limit 2–9 | OK |
| Edge | min_limit | Owned account, limit 1 | OK |
| Edge | max_limit | Owned account, limit 10 | OK |
| Negative | below_min | limit 0 | INVALID_ARGUMENT |
| Negative | above_max | limit 11 | INVALID_ARGUMENT |
| Negative | invalid_type | limit 2.5 | INVALID_ARGUMENT |
| Negative | missing_account | Alice has two accounts, unspecified account | MISSING_ARGUMENT |
| Negative | invalid_account | BAD-XYZ | INVALID_ARGUMENT |
| Negative | unauthorized | Account belongs to a different customer | ACCESS_DENIED |
| Negative | missing_limit | No explicit limit | MISSING_ARGUMENT |

The case envelope and provider response use strict Pydantic schemas under `schemas/`.
Business rules are implemented independently in `synthetic_data/validation.py`;
the scenario oracle table is in `synthetic_data/scenarios.py`. The golden dataset
contains 30 manually authored reference cases, not labels generated by the model.
The golden SHA-256 manifest detects accidental fixture changes; it is not a
cryptographic signature. Review new golden cases before changing the manifest.

## Quality metrics

| Metric | Definition | Default gate |
|---|---|---|
| Data Validity | Accepted records / reviewed records, including missing planned rows and extras | 100% |
| Dataset Coverage | Accepted scenario-language cells / 30 expected cells | 100% |
| Duplicate Rate | Reviewed records marked with duplicate ID or normalized prompt / reviewed records | 0% |
| Semantic Diversity Proxy | Mean within-language token Jaccard distance; account IDs and numbers masked | Informational |

The duplicate fingerprint includes language and trusted customer context, and
normalizes case, whitespace and Unicode. Duplicate IDs quarantine every copy.
A missing candidate is included in the denominator; unknown IDs are not accepted.
Coverage measures the **planned test matrix**, not the entire business domain.
The diversity proxy measures wording **lexically** and does not establish semantic
equivalence, grammatical accuracy, or true multilingual quality. Literal account
and limit fidelity and a transaction-intent keyword are checked; a model could
still change intent or introduce unrelated details without those checks detecting it.
Do not promote live candidates to golden data automatically. Thresholds live
in `config/quality_gates.json`; `--gates path.json` supports a separate profile.

## Output artifacts

| File | Purpose |
|---|---|
| plans.jsonl | Seeded planned scenarios and independent expected outcomes (generation only) |
| raw.jsonl | Untrusted candidate rows, retained for audit |
| validated.jsonl | Accepted canonical test cases |
| rejected.jsonl | Quarantined rows with reason codes; missing rows have raw=null |
| validated.csv | Spreadsheet-friendly accepted data, using Pandas |
| quality_report.json | Counters, matrix, gates, metadata and SHA-256 hashes |
| project01_dataset.json | Benchmark cases with reference ACCEPT/REJECT rules |
| project02_dataset.json | Tool selection, argument and backend result reference cases |

Downstream files are emitted only after the configured quality gate passes. For live
data, the JSON report explicitly marks human review as required. The exports are
candidate evaluation datasets, never automatic updates of the previous golden sets.

## Integration with projects 01 and 02

The exported datasets conform to the existing loader schemas.

- **01 LLM Behaviour Benchmark:** category `synthetic_banking_policy`, exact
  ACCEPT / REJECT rule, explicit synthetic policy and prompt.
- **02 AI Tool Calling Testing Framework:** `list_transactions` expected arguments
  and independently specified backend result for allowed cases; invalid, missing
  and unauthorized requests must not produce tool calls. Customer context is trusted.
  Local quality codes describe business decisions, not the dispatcher error response.

The sibling integration tests check the actual project 01 loader/evaluator and project
02 loader + synthetic API dispatcher results. If the sibling folders or their
dependencies are absent, those tests are explicitly skipped. Install project 02's
requirements separately to enable its cross-project check.

Existing project 01/02 mock providers have fixed case IDs and **do not** know
these new SYN/GOLD IDs. For actual model evaluation, configure their optional live
provider, or implement an independent mock decision fixture for the generated
datasets. Do not fake a model decision by returning the expected oracle.

Example (optional, real API requests; run from the corresponding sibling folder,
install its live requirements and export OPENAI_API_KEY first; use your supported model ID):

```bash
# In project 01:
python -m llm_benchmark --provider openai --model YOUR_MODEL_ID --repeats 1 \
  --dataset ../03-AI-Synthetic-Test-Data-Factory/reports/offline-demo/project01_dataset.json

# In project 02:
python -m tool_calling --provider openai --model YOUR_MODEL_ID --repeats 1 \
  --dataset ../03-AI-Synthetic-Test-Data-Factory/reports/offline-demo/project02_dataset.json
```

These separate commands may incur API charges. Neither is required to demonstrate
project 03 offline.

## Structure

```text
03-AI-Synthetic-Test-Data-Factory/
├── config/                  Quality gate thresholds
├── datasets/                Curated golden JSONL and hash
├── prompts/                 LLM generation instructions
├── schemas/                 Pydantic-generated JSON Schemas
├── synthetic_data/          CLI, plans, providers, validation, metrics, pipeline, exports
├── tests/                   Unit, contract, integration, optional live
├── examples/                Verified example runs and test evidence
├── reports/                 Local generated outputs (ignored by Git)
├── ci/project03.yml         Ready-to-copy GitHub Actions workflow
├── .env.example
├── requirements*.txt
├── pyproject.toml
├── README.md
├── GUIDE_PL.md
└── TEST_STRATEGY.md
```

For monorepo CI, copy `ci/project03.yml` to the **repository root**
`.github/workflows/project03.yml`. GitHub does not discover workflows nested under
project folders. That workflow runs offline tests, smoke generation and a negative
quality-gate test; no credentials are needed. See GUIDE_PL.md for a guided exercise.

# 01. LLM Behaviour Benchmark

A small, model-independent laboratory for testing instruction following, factual consistency, structured output, context handling, controlled wording variance and few-shot prompting.

## Architecture

```text
 Golden dataset -> Model provider -> Deterministic evaluator -> JSON report
                         ^                                      |
                    repeat N times                           compare
```

The mock providers are scripted test doubles. Their scores verify that the benchmark detects known behaviour; they are not actual LLM performance results.

## Quick start (Python 3.10+)

Run commands from this project directory.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m unittest discover -s tests -v
python -m llm_benchmark --provider mock --model stable --repeats 5 --output reports/stable.json
python -m llm_benchmark --provider mock --model flaky --repeats 5 --output reports/flaky.json
```

No API key or third-party runtime dependencies are required for mocks. The test suite also works with pytest:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -v
```

## Optional live OpenAI evaluation

The live adapter uses the Responses API and requires network access, an OpenAI API key with model access, and an account with sufficient API credits/billing. Install its optional dependency:

```bash
python -m pip install -r requirements-live.txt
```

Set `OPENAI_API_KEY` in your environment using a safe secret-management method (the `.env.example` file is a template, not automatically loaded). Choose a model ID available to your API account:

```bash
python -m llm_benchmark --provider openai --model YOUR_MODEL_ID --repeats 3 --output reports/model-a.json
```

A run executes 8 × 3 = 24 model requests. Run again with a different supported model and a different output filename to compare. Set `--temperature` only if the selected model accepts that parameter. If unsupported, requests may fail. Actual cost depends on model and token usage. Live integration is optional and has not been exercised against a real endpoint in this starter.

Official API reference: https://developers.openai.com/api/docs/guides/text

## Project layout

- `datasets/golden.json`: eight synthetic, manually specified benchmark cases.
- `llm_benchmark/dataset.py`: dataset validation and SHA-256 fingerprint.
- `llm_benchmark/providers.py`: common provider contract, two mock profiles and optional OpenAI adapter.
- `llm_benchmark/evaluator.py`: deterministic exact, JSON and keyword checks.
- `llm_benchmark/runner.py`: repeated execution, metrics and evidence records.
- `llm_benchmark/__main__.py`: command-line arguments and optional quality gate.
- `tests/`: tests for the benchmark itself, including deliberate failures.
- `reports/`: generated reports (ignored by Git by default).

## Evaluation results: expected mock benchmark

| Profile | Passes | Attempts | Pass rate |
|---|---:|---:|---:|
| stable | 40 | 40 | 100% |
| flaky | 26 | 40 | 65% |

Both profiles execute the same eight cases five times. The stable profile deliberately produces two acceptable textual variants for VAR-001: variation is not automatically a failure. The flaky profile introduces a controlled fault on alternating calls in seven cases.

## Quality gate

```bash
python -m llm_benchmark --model stable --min-pass-rate 0.90 --output reports/stable.json
python -m llm_benchmark --model flaky --min-pass-rate 0.90 --output reports/flaky.json
```

The second command should exit with code 1, demonstrating a failing gate while retaining the report. 0.90 is an illustrative threshold, not a production standard.

## Known limitations

- Eight synthetic cases are a smoke suite, not a comprehensive or statistically representative model benchmark.
- `exact` strips surrounding whitespace only and is appropriate for explicitly constrained outputs.
- Keyword checks are deliberately weak proxies; they can miss misleading wording and reject benign negations. They do not measure semantic correctness. Add human-reviewed semantic metrics in later modules.
- Exact text variety is not semantic variance. The same answer can be worded differently; consistent failure is also possible.
- Error and quality failure are tracked separately; all-attempt pass rate still penalizes API errors.
- P95 is the nearest-rank percentile of completed calls, and is unstable on tiny samples.
- Token totals include only attempts for which usage data is available. Model costs are not estimated.
- The live provider is contract-tested using a mock SDK, not a successful paid API request.
- Use only non-sensitive synthetic prompts: raw response text is written to JSON reports. Do not commit credentials or raw sensitive results.

See `TEST_STRATEGY.md` and `GUIDE_PL.md` for the testing strategy and hands-on steps.

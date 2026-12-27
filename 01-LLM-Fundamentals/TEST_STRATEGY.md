# Test Strategy

## Goals

Evaluate controlled model behaviour on reproducible prompts; validate the evaluation framework independently of the model.

## Test layers

| Layer | Tests | Execution |
|---|---|---|
| Unit | Dataset validation, exact / JSON / keyword evaluator, metrics | Offline |
| Integration | Repeated runner, stable and deliberately flaky providers | Offline |
| Contract | Adapter request/response mapping using a mocked SDK | Offline |
| CLI | Exit code, output reports and quality gate | Offline |
| Model evaluation | Golden dataset repeated against a chosen live model | Explicit opt-in; potentially paid |

## Test case design

| ID | Risk | Oracle |
|---|---|---|
| INS-001 | Model disregards output constraints | Exact READY |
| FACT-001/002 | Factual deviation under paraphrasing | Exact 42 in both |
| FMT-001 | Invalid JSON or type/shape mismatch | Exact JSON object |
| CTX-001 | Model ignores provided policy | Exact 24 |
| UNK-001 | Model invents absent information | Exact UNKNOWN |
| VAR-001 | Correct wording variation is mistakenly rejected; policy altered | Keyword checks, then planned human/semantic review |
| FEW-001 | Incorrect classification from examples | Exact POSITIVE |

## Metrics

- Overall pass rate = passed / all attempted calls (includes execution errors in denominator).
- Evaluated-only pass rate = passed / calls that returned and were evaluated.
- Per-case/group/category pass rate (do not rely solely on aggregate score).
- Exact-text diversity count per case = number of unique trimmed output strings among evaluated responses.
- P95 latency = nearest-rank quantile of completed calls, not including network errors.
- Token counts separately for attempts that returned both input and output usage.

## Release gate

For the starter, offline tests must all pass, the stable mock must pass 40/40, and the flaky mock must be detected. The 90% optional CLI gate is demonstrative. In real systems, establish thresholds based on risk, confidence intervals, baseline, category and severity; zero-tolerance criteria require separate per-case gates rather than only aggregate scores.

## Reproducibility

Preserve the report with dataset SHA-256, requested and (if returned) resolved model, repeat count, temperature setting, timestamps and per-attempt evidence. Compare same dataset, prompts and configuration. Omitted temperature means provider/model default, so document assumptions. No raw confidential data.
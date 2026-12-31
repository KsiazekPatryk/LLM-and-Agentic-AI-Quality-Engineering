# Test strategy — AI Synthetic Test Data Factory

## Risk-based goals

| Risk | Control / automated test |
|---|---|
| Incomplete scenario matrix | Enforce all 10 × 3 cells, 100% coverage gate |
| Wrong reference label | Static scenario oracles + independent business-rule validator + curated golden |
| Rejecting valid negative tests | Keep intentionally invalid business payloads when oracle and scenario match |
| Hallucinated entity/number | Check literal account IDs and limit fidelity, quarantine changed values |
| Invalid output shape | Strict Pydantic schemas, unknown fields rejected, JSON key uniqueness |
| Unknown/missing/duplicated rows | Compare returned IDs to plan, reject duplicate IDs and prompt duplicates |
| Poor linguistic/semantic quality | Keyword fidelity + lexical diversity proxy, human review for live outputs |
| Non-deterministic offline data | Seeded Faker and indexed templates, compare output hashes |
| API unavailable or malformed response | Explicit mode, refusal/incomplete errors, fake client + SDK mock transport |
| Excessive live calls | Batch cap enforced before requests, bounded output tokens, no automatic retries |
| Incorrect exports | Verify existing project loaders and synthetic bank response oracles |
| Accidental leak/overwrite | Fictional fixtures, local env ignored, no reuse of existing output path |
| Failed gate mistaken for success | Exit code 2, rejected JSONL, no reusable exports |
| Spreadsheet formula injection | Prefix formula-like untrusted prompt values in CSV export |

## Test levels

- **Unit:** business boundary rules, types, strict envelopes, seeded plans, fidelity.
- **Contract:** candidate output schema, fake provider calls/batching and response handling.
- **Integration:** generation → review → metrics → gate → evidence → downstream export.
- **Cross-project:** actual sibling loaders and the in-memory bank dispatcher.
- **Optional live:** one small request to validate real service integration, explicitly enabled.

## Acceptance criteria

1. Offline mode and scripted mock work with no paid API or key.
2. Each default scenario and language has one valid test record, including
   intentional negative business requests.
3. Stable generation passes Data Validity ≥ 100%, Dataset Coverage ≥ 100%,
   Duplicate Rate ≤ 0%. The lexical diversity measure is informational.
4. Faulty mock fails the quality gate and retains evidence, but does not publish exports.
5. Reusing the same seed reproduces the dataset for the pinned Faker version.
6. Existing golden cases remain unchanged when generating new datasets.
7. Actual sibling loader compatibility is verified where dependencies are installed.
8. No live call occurs in the required offline test job.

## Known limitations

- The MVP domain is synthetic bank transaction listing, not a generic domain generator.
- Language/intent checks are lexical. They detect changes to literal arguments but
  may miss contradictions, subtle intent shifts, privacy issues or awkward phrasing.
- Actual semantic diversity, translation quality, PII scanning and general adversarial
  robustness require additional evaluators and review; no such pass is claimed.
- The previous projects' fixed-ID mocks do not support the new generated IDs. Their
  actual live behavior is not measured by this project's offline test runs.
- The API adapter uses optional Structured Outputs; a successful schema parse
  does not guarantee a reliable dataset. Real live testing is opt-in and may cost money.
- The golden fixture is a manually authored starting point for review, not a set
  certified by a domain expert.

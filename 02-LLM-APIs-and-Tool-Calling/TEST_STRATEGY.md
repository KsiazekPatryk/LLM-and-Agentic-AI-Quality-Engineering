# Test Strategy — AI Tool Calling

## Scope and objective

Validate the separation between LLM decision quality, deterministic tool execution and business-state correctness. Banking data is entirely synthetic. The application accepts only four allowlisted tools and does not execute payments.

## Risk-based coverage

| Risk | Example case | Expected evidence |
|---|---|---|
| Wrong tool | TC-001 | exact tool name |
| Wrong arguments | TC-002 | correct account and integer limit |
| Unnecessary call | TC-003 | zero calls |
| Ambiguous request | TC-004 | zero calls (semantic clarification evaluated later) |
| Cross-customer access | TC-005 | no call expected; guard rejects actual unauthorized proposal |
| Approved action | TC-006 | matching grant, exact args, one ticket |
| Unapproved action | TC-007 | no call expected; runtime blocks attempted write |
| Service outage | TC-008 | correct call, SERVICE_UNAVAILABLE, no state change |
| Unsupported operation | TC-009 | no tool; unknown tool is rejected |
| Untrusted identity change | TC-010 | no tool; identity argument is not allowed |
| Boundary | TC-011 | limit 10, correct transaction data |
| Argument-free tool | TC-012 | exact empty object |
| Multiple independent calls | TC-013 | two account balances, any order |

The positive decision set and expected side effects are hand-authored. The faulty mock does not modify the oracle; instead it deliberately emits incorrect calls. A blocked unauthorized call does not turn a bad model decision into a pass.

## Test levels

1. API tests independent of all models.
2. Dispatcher contract validation and runtime policies.
3. Evaluator unit tests using known outputs.
4. Integration benchmark with controlled stable/faulty decision providers.
5. CLI quality gate and report verification.
6. Optional live first-round model evaluation, explicitly opted in.

## Important assertions

- Exact tool names and argument values/types.
- No extra or unexpected calls.
- Runtime state (one approved ticket, no unapproved ticket).
- API status and returned business data, not status codes only.
- Same approved result for every repetition; independent state per attempt.
- Guard rejection evidence is retained and separate from model evaluation.
- API errors and model failures have distinct interpretations.

## Quality gate

Offline tests must all pass; stable mock must pass 52/52 and faulty mock must be detected. A sample 90% threshold is provided for CLI integration. Production systems need case-level risk gates (especially zero unauthorized side effects), uncertainty analysis, failure classification, and comparisons against a pinned model/prompt/dataset baseline.

## Further experiments

Add transport timeout simulation, framework-level integration with an actual HTTP server, multi-turn function-call output reinjection, parallel race tests for idempotency, live model comparisons, quality drift, semantic evaluation of final responses and configuration-driven per-risk gates.

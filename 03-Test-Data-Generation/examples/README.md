# Verified example runs

These are actual offline/mocked runs generated during development using Python 3.12.
The reports are examples and are not measurements of a real LLM.

| Run | Accepted/reviewed | Required cells covered | Gate |
|---|---:|---:|---|
| offline | 30/30 | 30/30 | PASS |
| offline-90 | 90/90 | 30/30 | PASS |
| mock-stable | 30/30 | 30/30 | PASS |
| mock-faulty | 25/31 | 25/30 | FAIL (expected) |
| golden-check | 30/30 | 30/30 | PASS |

test-results.txt records the offline test run including available sibling projects
and the optional SDK mock HTTP transport. No paid API was called. The real live
smoke was separately collected and skipped because live was not enabled.
On standalone installations, the sibling checks and the SDK transport test
skip if their optional dependencies are absent.

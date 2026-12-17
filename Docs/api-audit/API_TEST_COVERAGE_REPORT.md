# Test coverage

The branch suite is 106 tests. Those tests do not map onto the 405 application operations.

| Label | Meaning in this audit |
|---|---|
| AUTOMATED_TEST_PASSED | A named test asserts that scenario. See the scenario matrix for the few that qualify |
| SOURCE_VERIFIED | Read from current source. Not executed for that API |
| REQUIRES_VERIFICATION | Not traced |
| NOT_APPLICABLE | Framework documentation routes and non-HTTP workers |

No scenario in this audit is marked `RUNTIME_VERIFIED` or `AUTOMATED_TEST_FAILED`.

The 106 passing tests cover care status, passwords, the error-handling contract, financial authority, IPD billing and insurance calculations, module access, Redis list cache, and session deadline. They do not exercise each route's success and failure JSON.

Proposed tests, after a real trace, belong beside the existing module tests in `tests/`. No new test files were added by this audit.

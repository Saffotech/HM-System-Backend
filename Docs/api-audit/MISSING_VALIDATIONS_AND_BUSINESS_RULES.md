# Missing validations and business rules

No new field-level defect list was produced. The 1441 OpenAPI fields were extracted, not executed, and were not compared with database constraints.

Previous identifiers S-01 through S-09 were not found in this repository. They were not re-verified and are not repeated here.

## Confirmed from the error-handling work already on this branch

These are properties of the current handler, not newly discovered route bugs.

| ID | Severity | Fact |
|---|---|---|
| AUDIT-001 | Medium | A 4xx `HTTPException` detail is still the caller's string. A message that contains a patient identifier or address is returned when it does not match `_INTERNAL_MARKERS` |
| AUDIT-002 | Low | Custom validation text that is not in `_REVIEWED_VALIDATION_MESSAGES` is replaced with a generic fallback, including helpful schema sentences that were missed when the allowlist was written |
| AUDIT-003 | Low | `logger.exception` remains in services outside the error handler. Those logs can include exception text. This pass did not open each call |

## Not established

Whitespace bypass, enum holes, create versus update drift, missing tenant checks, and race conditions are not listed as defects. They require the unfinished per-operation trace.

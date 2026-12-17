# Prioritized fix plan

No application fix is proposed for a business rule in this audit. The per-operation trace is unfinished, and the instruction was to audit before changing code.

| ID | Severity | Proposal | Application change now |
|---|---|---|---|
| AUDIT-002 | Low | After the field trace, add any reviewed static validator sentence that was omitted from `_REVIEWED_VALIDATION_MESSAGES` | Do not change until the omitted sentences are listed from the schemas |
| AUDIT-001 | Medium | Review 4xx details that interpolate identifiers. Keep the ones staff are supposed to see. This was not done field by field | No |
| AUDIT-003 | Low | Replace remaining `logger.exception` calls that can log statement text with the type-only pattern used by the unhandled handler | No, until each call is read |

There is no database migration in this plan.

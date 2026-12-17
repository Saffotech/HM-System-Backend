# Field validation matrix

Per-operation field tables are in `modules/`. Each application operation in `MASTER_API_INVENTORY.md` has a section in the module file for its router.

## How to read a row

| Column | Meaning |
|---|---|
| Field | Body path, query name, path name, or header name as OpenAPI reports it |
| In | `body`, `query`, `path`, or `header` |
| Required | OpenAPI `required` |
| Nullable | An `anyOf` branch with `type: null` |
| Constraints | Type, format, enum, length, and numeric bounds present in the schema |

## Scenarios that follow from those columns

Apply a scenario only when the column makes it relevant.

| Scenario | When it applies | Current result | Verification |
|---|---|---|---|
| Valid input | A value inside the declared constraints | HTTP success status from the inventory, body from the route. Not captured here | REQUIRES_VERIFICATION |
| Missing | Required is true | VR-MISSING or VR-422 | SOURCE_VERIFIED for the handler. Not executed per field |
| Null | Nullable is true | Accepted by the schema unless a validator rejects it | REQUIRES_VERIFICATION |
| Null | Nullable is false and the schema rejects null | VR-422 | SOURCE_VERIFIED only as a schema rule |
| Empty string, whitespace, length, range, email, phone, date, enum | Only when that constraint or a schema validator exists | Model validator or VR-FALLBACK | REQUIRES_VERIFICATION per field |
| Unexpected property | Only when the model sets `extra=forbid`. OpenAPI shows `additionalProperties=false` when it was emitted | VR-422 | REQUIRES_VERIFICATION per model |
| Nested object and array item | Rows whose field path contains `.` or `[]` | Same rules | SOURCE_VERIFIED as schema shape only |

Non-applicable scenarios are those whose column is absent. They are not defects.

No test input was executed for these 1441 fields during this audit. Do not mark them `AUTOMATED_TEST_PASSED`.

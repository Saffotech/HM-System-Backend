# Automated API audit summary

Static analysis only. Business rules and runtime behavior are not verified.

| Metric | Count |
|---|---|
| application_apis | 405 |
| fields | 1441 |
| exceptions | 909 |
| caught_exception_handlers | 237 |
| potential_issue_rows_before_grouping | 143 |
| unique_root_causes | 124 |
| unresolved_call_paths | 6 |
| apis_with_unresolved_calls | 6 |
| apis_flagged_for_manual_review | 6 |
| unmapped_ids | 0 |

Per-API field scenarios and static exceptions are in `api_inventory.json`.
Shared validation and auth rules stay in `docs/api-audit/SHARED_VALIDATION_RULES.md` and `SHARED_EXCEPTION_CONTRACTS.md`.
Potential issues are heuristics. They are not confirmed defects.

The 12 manually traced operations remain in `docs/api-audit/batches/API-0001-0012.md`.

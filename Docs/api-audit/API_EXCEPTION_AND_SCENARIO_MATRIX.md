# Exception and scenario matrix

Individual business scenarios are **not** written for the 405 application operations. Filling them without reading each service would invent payloads and messages.

Until that trace exists, every application API ID in `MASTER_API_INVENTORY.md` has this status:

| Column | Value for every application API ID |
|---|---|
| Scenario ID | Not assigned. Use `{API-ID}-PENDING` |
| Preconditions | Not traced |
| Current business status and JSON | Not traced, except the shared envelope when an `HTTPException` leaves the service |
| Expected correction | No correction is proposed until the branch is read |
| Frontend and mobile action | Not assigned |
| Verification | REQUIRES_VERIFICATION |

## Scenarios that were read in source

| Scenario ID | API | Condition | Current status | Current JSON | Source | Verification |
|---|---|---|---|---|---|---|
| CRM-LEAD-DUP-001 | `POST /crm/leads` (`Services/lead_service.py` `create_lead`) | `_find_duplicates` returns matches and `allow_duplicate` is false | 409 | `detail` is the hospital-match sentence, `code` `DUPLICATE_HOSPITAL`, `errors` `[]`, `meta.matches` limited to the lead or hospital fields in `_authorize_meta` | `create_lead` and `_authorize_meta` | SOURCE_VERIFIED. `test_create_lead_preserves_duplicate_matches` and `test_duplicate_hospital_metadata_is_allowlisted` passed in the suite |
| MOD-DENY-001 | Any staff path in `MODULE_PATH_PREFIXES` when `module_denied_detail` returns a string | Module missing for a bearer user | 403 | `{"detail":"<that string>","code":"PERMISSION_DENIED","errors":[]}` | `main.py` `require_path_module` | SOURCE_VERIFIED. Middleware shape is covered by `test_middleware_module_denial_shape` |
| ERR-500-001 | Any route whose handler raises an exception that is not `HTTPException` | Unexpected failure | 500 | Generic internal sentence, `INTERNAL_SERVER_ERROR`, empty `errors` | `ServerErrorGuard`, `unhandled_exception_handler` | AUTOMATED_TEST_PASSED for the test app route `/crash`, not for each production route |
| ERR-500-002 | Any explicit `HTTPException` 5xx whose detail is not on the allowlist | Sensitive or arbitrary server text | Same generic 5xx sentence for that status. `errors` and `meta` dropped | `_public_server_detail` | AUTOMATED_TEST_PASSED for the test routes `/leak-500` and `/leak-503` |
| VAL-SHORT-001 | A Pydantic validator whose message is not on the allowlist | Message contains the submitted value, including 1 to 3 characters | 422 | `Invalid value` and the value is not in the body | `_validation_message` | AUTOMATED_TEST_PASSED for the test model, not for each production schema |
| UPLOAD-404-001 | `GET /uploads/legal_documents/...` | Blocked public path | 404 | Empty body | `GuardedUploads.get_response` | AUTOMATED_TEST_PASSED in `test_live_app_health_uploads_and_openapi` |

Framework routes `API-0404` through `API-0407` are documentation pages. They are `NOT_APPLICABLE` for the business scenario matrix.

`/health` returns `{"api":"ok","database":"ok|down","redis":"ok|down"}` with HTTP 200 even when a dependency is down. That shape is in `main.py` `health`. It is not wrapped in the error envelope.

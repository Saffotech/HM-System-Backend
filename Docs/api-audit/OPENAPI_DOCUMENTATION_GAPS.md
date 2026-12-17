# OpenAPI gaps

Source: `app.openapi()` compared with `http_errors.py` `install_openapi`.

| Gap | Evidence | Proposed documentation change |
|---|---|---|
| Success schemas | Inventory rows whose response model is `none` have no JSON schema for the success body | Add `response_model` only after each body is confirmed. Not done in this audit |
| Error statuses | `install_openapi` rewrites an existing HTTP 422 entry to `ErrorResponse`. It does not add 401, 403, 404, 409, or 500 to operations that do not already declare them | Document those statuses only on operations that actually raise them |
| CRM 409 | `POST /crm/leads` references `DuplicateHospitalErrorResponse` | Matches the handler |
| File and empty bodies | `/uploads` is a mount and is not an OpenAPI operation. HTTP 204 responses are not given a JSON error schema | Leave them out of `ErrorResponse` |
| Framework pages | `/docs`, `/redoc`, and `/openapi.json` are not hospital APIs | No business schema required |

A route-by-route list of missing error status codes was not produced. That list is the same remaining trace as the scenario matrix.

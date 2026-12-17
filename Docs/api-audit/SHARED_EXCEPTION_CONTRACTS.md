# Shared exception contracts

Current behavior from `http_errors.py` and `database.py`. This is the envelope every `HTTPException` receives. It does not list each raise site.

## Envelope

```json
{
  "detail": "Human-readable error message",
  "code": "ERROR_CODE",
  "errors": []
}
```

`meta` is included only for `DUPLICATE_HOSPITAL` after `_authorize_meta`.

## Status codes

| Status | Code | Public detail rule |
|---|---|---|
| 400 | `BAD_REQUEST` | Caller string, unless it matches an internal marker in `_looks_internal` |
| 401 | `UNAUTHORIZED` | Caller string. `WWW-Authenticate` is preserved |
| 403 | `PERMISSION_DENIED` | Caller string. Module middleware uses `module_access_denied_response` |
| 404 | `NOT_FOUND` | Caller string, including framework 404 |
| 405 | `METHOD_NOT_ALLOWED` | Framework message. `Allow` is preserved |
| 409 | `CONFLICT` | Caller string, unless the code is `DUPLICATE_HOSPITAL` |
| 422 | `VALIDATION_ERROR` | See shared validation rules. A manual `HTTPException(422)` uses the caller string, not the validation array, unless `errors` was supplied |
| 429 | `RATE_LIMIT_EXCEEDED` | Caller string. `Retry-After` is preserved |
| 500 | `INTERNAL_SERVER_ERROR` | Allowlist in `_REVIEWED_SERVER_MESSAGES`, or the lab-department seed template. Otherwise `Something went wrong. Please try again later.` `errors` and `meta` are removed |
| 502 | `BAD_GATEWAY` | Only the reviewed sentence |
| 503 | `SERVICE_UNAVAILABLE` | Only the reviewed sentences, including document-email queue failure and the client-document disabled messages |
| 504 | `GATEWAY_TIMEOUT` | Only the reviewed sentence |
| Other | `HTTP_<status>` | 4xx caller string. 5xx uses the generic server sentence |

## Rollback

`get_db` in `database.py` rolls the session back and re-raises. `ServerErrorGuard` runs after that dependency unwind. Services that commit before a later failure can still leave a partial write. Those call sites were not enumerated in this pass.

## Raised exception classes seen in application code

Most business failures use `fastapi.HTTPException`. `APIError` is raised only from `Services/lead_service.py` `create_lead`. `RequestValidationError` is produced by FastAPI before the service runs. `PayloadCryptoError` and `FileValidationError` are caught and re-raised as `HTTPException`.

Line-level raise sites were counted with a search for `raise HTTPException(`. That count is not a scenario matrix. Mapping each site to an API ID is remaining work.

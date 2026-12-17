# API coverage tracker

This audit is **not complete**. The route inventory and OpenAPI field lists cover every registered operation. Business-rule and exception scenarios have not been traced operation by operation.

## Counts from `app.routes` and `app.openapi()`

| Item | Count | Status |
|---|---|---|
| Path entries in OpenAPI | 326 | SOURCE_VERIFIED |
| Method and path pairs in the inventory | 409 | SOURCE_VERIFIED |
| FastAPI framework documentation routes inside that 409 | 4 (`/docs`, `/docs/oauth2-redirect`, `/openapi.json`, `/redoc`) | Excluded from business scenarios |
| Application operations | 405 | Inventory complete, scenario trace incomplete |
| Mounted file route | 1 (`/uploads`, `GuardedUploads`) | Excluded from the operation count. Empty HTTP 404 for `legal_documents` is implemented in `main.py` `GuardedUploads.get_response` |
| Router modules | 75 | Field files generated |
| OpenAPI request fields walked | 1441 | Schema contract only. Not runtime-tested per field |
| Operations with a source scenario matrix | 12 (`API-0001`–`API-0012`) | Remaining application operations: 393. Next ID: `API-0013` |
| Existing automated tests | 106 passed on the last full run of this branch | Do not treat this as scenario coverage |

The earlier figure of 409 API operations matches this inventory total, which includes the four framework documentation routes. Application `APIRoute` operations are 405.

## Exclusions

- `HEAD` and `OPTIONS` are not separate operations. FastAPI adds them beside each route.
- `/uploads` is a static mount, not an `APIRoute`.
- Background renewal and email workers are not HTTP operations.

## Where each operation is documented

| Artifact | What it contains |
|---|---|
| `MASTER_API_INVENTORY.md` | API ID, method, path, module, function, whether OpenAPI declares security, declared success status, response model name |
| `modules/*.md` | Request fields taken from that operation's OpenAPI parameters and body schema |
| This file | What has and has not been traced |

## Progress

| Batch | State |
|---|---|
| Route discovery | Done |
| OpenAPI field extraction | Done |
| Shared error contract | Documented from `http_errors.py` |
| API-0001 through API-0012 | Source audit written in `batches/API-0001-0012.md`. Runtime tests not run. Next manual API is `API-0013` |
| Automated scan | `scripts/api_auditor.py` writes `docs/api-audit/generated/`. Static only. It does not replace the manual scenario matrix |

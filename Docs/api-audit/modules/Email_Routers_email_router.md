# Fields for `Email.Routers.email_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0001 GET `/platform/email/jobs`

Function `list_jobs` in `Email.Routers.email_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0002 GET `/platform/email/jobs/{job_id}`

Function `read_job` in `Email.Routers.email_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `job_id` | path | True | False | type=integer |

## API-0003 POST `/platform/email/jobs/{job_id}/retry`

Function `retry_job` in `Email.Routers.email_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `job_id` | path | True | False | type=integer |


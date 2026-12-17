# Fields for `Routers.manager_reports_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0180 GET `/admin-manager/reports/overview`

Function `reports_overview` in `Routers.manager_reports_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `from_date` | query | False | True | untyped in OpenAPI |
| `to_date` | query | False | True | untyped in OpenAPI |

## API-0181 GET `/admin-manager/reports/visits`

Function `reports_visits` in `Routers.manager_reports_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `from_date` | query | False | True | untyped in OpenAPI |
| `to_date` | query | False | True | untyped in OpenAPI |
| `department_id` | query | False | True | untyped in OpenAPI |
| `source` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |


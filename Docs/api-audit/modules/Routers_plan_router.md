# Fields for `Routers.plan_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0345 GET `/platform/plans`

Function `read_plans` in `Routers.plan_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0346 POST `/platform/plans`

Function `add_plan` in `Routers.plan_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `name` | body | True | False | type=string; maxLength=50 |
| `monthly_price` | body | True | False | type=integer; maximum=10000000.0 |
| `annual_months_charged` | body | False | False | type=integer; minimum=1.0; maximum=24.0 |

## API-0347 DELETE `/platform/plans/{plan_id}`

Function `remove_plan` in `Routers.plan_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `plan_id` | path | True | False | type=integer |

## API-0348 PATCH `/platform/plans/{plan_id}`

Function `edit_plan` in `Routers.plan_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `plan_id` | path | True | False | type=integer |
| `name` | body | False | True | untyped in OpenAPI |
| `monthly_price` | body | False | True | untyped in OpenAPI |
| `annual_months_charged` | body | False | True | untyped in OpenAPI |

## API-0349 POST `/platform/plans/{plan_id}/activate`

Function `activate` in `Routers.plan_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `plan_id` | path | True | False | type=integer |

## API-0350 POST `/platform/plans/{plan_id}/deactivate`

Function `deactivate` in `Routers.plan_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `plan_id` | path | True | False | type=integer |


# Fields for `Routers.nurse_workforce_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0247 GET `/admin-manager/nurse-workforce/dashboard`

Function `workforce_dashboard` in `Routers.nurse_workforce_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `target_date` | query | False | True | untyped in OpenAPI |

## API-0248 GET `/admin-manager/nurse-workforce/roster`

Function `list_roster` in `Routers.nurse_workforce_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `date_from` | query | False | True | untyped in OpenAPI |
| `date_to` | query | False | True | untyped in OpenAPI |
| `nurse_id` | query | False | True | untyped in OpenAPI |
| `shift_id` | query | False | True | untyped in OpenAPI |
| `department_id` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=200 |

## API-0249 POST `/admin-manager/nurse-workforce/roster`

Function `create_roster` in `Routers.nurse_workforce_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `nurse_id` | body | True | False | type=integer; minimum=1.0 |
| `shift_id` | body | True | False | type=integer; minimum=1.0 |
| `department_id` | body | False | True | untyped in OpenAPI |
| `roster_date` | body | True | False | type=string; format=date |
| `status` | body | False | False | type=string |
| `notes` | body | False | True | untyped in OpenAPI |

## API-0250 POST `/admin-manager/nurse-workforce/roster/bulk`

Function `bulk_roster` in `Routers.nurse_workforce_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `nurse_ids` | body | True | False | type=array; minItems=1 |
| `shift_id` | body | True | False | type=integer; minimum=1.0 |
| `department_id` | body | False | True | untyped in OpenAPI |
| `dates` | body | True | False | type=array; minItems=1 |
| `notes` | body | False | True | untyped in OpenAPI |

## API-0251 DELETE `/admin-manager/nurse-workforce/roster/{roster_id}`

Function `delete_roster` in `Routers.nurse_workforce_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `roster_id` | path | True | False | type=integer; minimum=1 |

## API-0252 GET `/admin-manager/nurse-workforce/shifts`

Function `list_shifts` in `Routers.nurse_workforce_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `is_active` | query | False | True | untyped in OpenAPI |

## API-0253 POST `/admin-manager/nurse-workforce/shifts`

Function `create_shift` in `Routers.nurse_workforce_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `name` | body | True | False | type=string; minLength=1; maxLength=100 |
| `code` | body | False | True | untyped in OpenAPI |
| `start_time` | body | True | False | type=string; format=time |
| `end_time` | body | True | False | type=string; format=time |
| `grace_minutes` | body | False | False | type=integer; minimum=0.0; maximum=180.0 |
| `color` | body | False | True | untyped in OpenAPI |
| `is_active` | body | False | False | type=boolean |
| `is_template` | body | False | False | type=boolean |
| `weekly_mask` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |

## API-0254 DELETE `/admin-manager/nurse-workforce/shifts/{shift_id}`

Function `delete_shift` in `Routers.nurse_workforce_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `shift_id` | path | True | False | type=integer; minimum=1 |

## API-0255 PUT `/admin-manager/nurse-workforce/shifts/{shift_id}`

Function `update_shift` in `Routers.nurse_workforce_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `shift_id` | path | True | False | type=integer; minimum=1 |
| `name` | body | False | True | untyped in OpenAPI |
| `code` | body | False | True | untyped in OpenAPI |
| `start_time` | body | False | True | untyped in OpenAPI |
| `end_time` | body | False | True | untyped in OpenAPI |
| `grace_minutes` | body | False | True | untyped in OpenAPI |
| `color` | body | False | True | untyped in OpenAPI |
| `is_active` | body | False | True | untyped in OpenAPI |
| `is_template` | body | False | True | untyped in OpenAPI |
| `weekly_mask` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |


# Fields for `Routers.nurse_shift_bed_allocation_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0234 GET `/admin-manager/nurse-bed-allocations`

Function `list_allocations` in `Routers.nurse_shift_bed_allocation_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `nurse_id` | query | False | True | untyped in OpenAPI |
| `bed_id` | query | False | True | untyped in OpenAPI |
| `shift_date` | query | False | True | untyped in OpenAPI |
| `shift_name` | query | False | True | untyped in OpenAPI |
| `department_id` | query | False | True | untyped in OpenAPI |
| `ward_name` | query | False | True | untyped in OpenAPI |
| `is_active` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0235 POST `/admin-manager/nurse-bed-allocations`

Function `create_allocation` in `Routers.nurse_shift_bed_allocation_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `nurse_id` | body | True | False | type=integer; minimum=1.0 |
| `bed_id` | body | True | False | type=integer; minimum=1.0 |
| `shift_date` | body | True | False | type=string; format=date |
| `assigned_until` | body | False | True | untyped in OpenAPI |
| `shift_name` | body | False | True | untyped in OpenAPI |
| `shift_start` | body | False | True | untyped in OpenAPI |
| `shift_end` | body | False | True | untyped in OpenAPI |
| `department_id` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |

## API-0236 POST `/admin-manager/nurse-bed-allocations/bulk`

Function `bulk_create_allocations` in `Routers.nurse_shift_bed_allocation_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `nurse_id` | body | True | False | type=integer; minimum=1.0 |
| `bed_ids` | body | True | False | type=array; minItems=1 |
| `shift_date` | body | True | False | type=string; format=date |
| `assigned_until` | body | False | True | untyped in OpenAPI |
| `shift_name` | body | False | True | untyped in OpenAPI |
| `shift_start` | body | False | True | untyped in OpenAPI |
| `shift_end` | body | False | True | untyped in OpenAPI |
| `department_id` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |

## API-0237 DELETE `/admin-manager/nurse-bed-allocations/{allocation_id}`

Function `delete_allocation` in `Routers.nurse_shift_bed_allocation_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `allocation_id` | path | True | False | type=integer; minimum=1 |

## API-0238 GET `/admin-manager/nurse-bed-allocations/{allocation_id}`

Function `get_allocation` in `Routers.nurse_shift_bed_allocation_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `allocation_id` | path | True | False | type=integer; minimum=1 |

## API-0239 PUT `/admin-manager/nurse-bed-allocations/{allocation_id}`

Function `update_allocation` in `Routers.nurse_shift_bed_allocation_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `allocation_id` | path | True | False | type=integer; minimum=1 |
| `nurse_id` | body | False | True | untyped in OpenAPI |
| `bed_id` | body | False | True | untyped in OpenAPI |
| `shift_date` | body | False | True | untyped in OpenAPI |
| `assigned_until` | body | False | True | untyped in OpenAPI |
| `shift_name` | body | False | True | untyped in OpenAPI |
| `shift_start` | body | False | True | untyped in OpenAPI |
| `shift_end` | body | False | True | untyped in OpenAPI |
| `department_id` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |
| `is_active` | body | False | True | untyped in OpenAPI |

## API-0240 PUT `/admin-manager/nurse-bed-allocations/{allocation_id}/deactivate`

Function `deactivate_allocation` in `Routers.nurse_shift_bed_allocation_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `allocation_id` | path | True | False | type=integer; minimum=1 |


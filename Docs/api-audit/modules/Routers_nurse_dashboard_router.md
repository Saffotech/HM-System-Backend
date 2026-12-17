# Fields for `Routers.nurse_dashboard_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0197 GET `/nurse/beds/allocation-summary`

Function `get_bed_allocation_summary` in `Routers.nurse_dashboard_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `assignment_date` | query | False | True | untyped in OpenAPI |
| `shift_name` | query | False | True | untyped in OpenAPI |

## API-0198 GET `/nurse/beds/patients`

Function `get_bed_assigned_patients` in `Routers.nurse_dashboard_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |
| `search` | query | False | True | untyped in OpenAPI |
| `ward_name` | query | False | True | untyped in OpenAPI |
| `bed_number` | query | False | True | untyped in OpenAPI |
| `department_id` | query | False | True | untyped in OpenAPI |
| `patient_id` | query | False | True | untyped in OpenAPI |
| `patient_uid` | query | False | True | untyped in OpenAPI |
| `allocated_only` | query | False | False | type=boolean |
| `assignment_date` | query | False | True | untyped in OpenAPI |
| `shift_name` | query | False | True | untyped in OpenAPI |

## API-0199 GET `/nurse/my-duty`

Function `get_my_duty` in `Routers.nurse_dashboard_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0200 GET `/nurse/queue/today`

Function `get_today_queue` in `Routers.nurse_dashboard_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `search` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `doctor_id` | query | False | True | untyped in OpenAPI |
| `patient_id` | query | False | True | untyped in OpenAPI |
| `patient_uid` | query | False | True | untyped in OpenAPI |
| `priority` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |


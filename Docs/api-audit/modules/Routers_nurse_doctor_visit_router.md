# Fields for `Routers.nurse_doctor_visit_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0201 GET `/nurse/doctor-visits`

Function `list_doctor_visits` in `Routers.nurse_doctor_visit_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | query | False | True | untyped in OpenAPI |
| `patient_uid` | query | False | True | untyped in OpenAPI |
| `doctor_id` | query | False | True | untyped in OpenAPI |
| `visit_date` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `allocated_only` | query | False | False | type=boolean |
| `assignment_date` | query | False | True | untyped in OpenAPI |
| `shift_name` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0202 POST `/nurse/doctor-visits`

Function `create_doctor_visit` in `Routers.nurse_doctor_visit_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | body | False | True | untyped in OpenAPI |
| `appointment_id` | body | False | True | untyped in OpenAPI |
| `doctor_id` | body | True | False | type=integer; minimum=1.0 |
| `department_id` | body | False | True | untyped in OpenAPI |
| `visited_at` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |

## API-0203 GET `/nurse/doctor-visits/doctors`

Function `list_active_doctors` in `Routers.nurse_doctor_visit_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `search` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0204 PUT `/nurse/doctor-visits/{visit_id}`

Function `update_doctor_visit` in `Routers.nurse_doctor_visit_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `visit_id` | path | True | False | type=integer; minimum=1 |
| `doctor_id` | body | False | True | untyped in OpenAPI |
| `department_id` | body | False | True | untyped in OpenAPI |
| `visited_at` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |

## API-0205 PUT `/nurse/doctor-visits/{visit_id}/void`

Function `void_doctor_visit` in `Routers.nurse_doctor_visit_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `visit_id` | path | True | False | type=integer; minimum=1 |
| `void_reason` | body | True | False | type=string; minLength=3; maxLength=500 |


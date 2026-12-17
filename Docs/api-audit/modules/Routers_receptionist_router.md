# Fields for `Routers.receptionist_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0370 GET `/receptionist/dashboard`

Function `receptionist_dashboard` in `Routers.receptionist_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `doctor_id` | query | False | True | untyped in OpenAPI |
| `department_id` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |

## API-0371 GET `/receptionist/doctor-queue/{doctor_id}`

Function `receptionist_doctor_queue` in `Routers.receptionist_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `doctor_id` | path | True | False | type=integer |
| `status` | query | False | True | untyped in OpenAPI |
| `payment_status` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `date` | query | False | True | untyped in OpenAPI |
| `page` | query | False | True | untyped in OpenAPI |
| `limit` | query | False | True | untyped in OpenAPI |

## API-0372 GET `/receptionist/doctors/schedule`

Function `receptionist_doctors_schedule` in `Routers.receptionist_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `date` | query | True | False | type=string; format=date |
| `doctor_id` | query | False | True | untyped in OpenAPI |
| `department_id` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `include_slots` | query | False | False | type=boolean |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0373 GET `/receptionist/pricing`

Function `get_pricing` in `Routers.receptionist_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0374 GET `/receptionist/queue-history`

Function `receptionist_queue_history` in `Routers.receptionist_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `date` | query | False | True | untyped in OpenAPI |
| `date_from` | query | False | True | untyped in OpenAPI |
| `date_to` | query | False | True | untyped in OpenAPI |
| `doctor_id` | query | False | True | untyped in OpenAPI |
| `department_id` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `payment_status` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0375 GET `/receptionist/reference/departments`

Function `reference_departments` in `Routers.receptionist_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0376 GET `/receptionist/reference/doctors/{department_id}`

Function `reference_doctors` in `Routers.receptionist_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `department_id` | path | True | False | type=integer |

## API-0377 GET `/receptionist/today-queue`

Function `receptionist_today_queue` in `Routers.receptionist_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `doctor_id` | query | False | True | untyped in OpenAPI |
| `department_id` | query | False | True | untyped in OpenAPI |
| `doctor_name` | query | False | True | untyped in OpenAPI |
| `patient_id` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `payment_status` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |


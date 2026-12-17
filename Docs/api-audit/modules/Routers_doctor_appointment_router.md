# Fields for `Routers.doctor_appointment_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0037 GET `/appointments/by-date/{appointment_date}`

Function `get_appointments_by_date` in `Routers.doctor_appointment_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_date` | path | True | False | type=string; format=date |
| `page` | query | False | True | untyped in OpenAPI |
| `page_size` | query | False | True | untyped in OpenAPI |

## API-0038 GET `/appointments/history`

Function `get_appointment_history` in `Routers.doctor_appointment_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0039 GET `/appointments/today`

Function `get_today_appointments` in `Routers.doctor_appointment_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `page` | query | False | True | untyped in OpenAPI |
| `page_size` | query | False | True | untyped in OpenAPI |

## API-0040 GET `/appointments/{appointment_id}`

Function `get_appointment_by_id` in `Routers.doctor_appointment_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | path | True | False | type=integer |

## API-0041 PUT `/appointments/{appointment_id}/status`

Function `update_appointment_status` in `Routers.doctor_appointment_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | path | True | False | type=integer |
| `status` | body | True | False | type=string; enum=completed,cancelled |


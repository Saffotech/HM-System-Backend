# Fields for `Routers.patient_portal_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0310 GET `/patient/appointments`

Function `list_my_appointments` in `Routers.patient_portal_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0311 POST `/patient/appointments`

Function `book_appointment` in `Routers.patient_portal_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `doctor_id` | body | True | False | type=integer |
| `department_id` | body | True | False | type=integer |
| `scheduled_at` | body | True | False | type=string; format=date-time |
| `reason` | body | False | True | untyped in OpenAPI |

## API-0312 GET `/patient/appointments/{appointment_id}/bill`

Function `preview_bill` in `Routers.patient_portal_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | path | True | False | type=integer |

## API-0313 POST `/patient/appointments/{appointment_id}/bill`

Function `create_bill` in `Routers.patient_portal_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | path | True | False | type=integer |

## API-0314 POST `/patient/appointments/{appointment_id}/pay`

Function `pay_bill` in `Routers.patient_portal_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | path | True | False | type=integer |
| `payment_mode` | body | False | False | type=string |
| `paid_amount` | body | True | False | type=number |
| `transaction_reference` | body | False | True | untyped in OpenAPI |

## API-0315 GET `/patient/departments`

Function `departments` in `Routers.patient_portal_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0316 GET `/patient/departments/{department_id}/doctors`

Function `doctors` in `Routers.patient_portal_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `department_id` | path | True | False | type=integer |

## API-0317 GET `/patient/doctors/{doctor_id}/slots`

Function `slots` in `Routers.patient_portal_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `doctor_id` | path | True | False | type=integer |
| `department_id` | query | True | False | type=integer |
| `date` | query | True | False | type=string |


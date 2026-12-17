# Fields for `Routers.doctor_consultation_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0042 GET `/consultations/appointment/{appointment_id}`

Function `get_consultation_context` in `Routers.doctor_consultation_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | path | True | False | type=integer |

## API-0043 POST `/consultations/save`

Function `save_consultation` in `Routers.doctor_consultation_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | body | True | False | type=integer |
| `clinical` | body | False | False | type=object |
| `clinical.symptoms` | body | False | True | untyped in OpenAPI |
| `clinical.diagnosis` | body | False | True | untyped in OpenAPI |
| `clinical.notes` | body | False | True | untyped in OpenAPI |
| `clinical.follow_up_date` | body | False | True | untyped in OpenAPI |
| `prescription` | body | False | True | untyped in OpenAPI |


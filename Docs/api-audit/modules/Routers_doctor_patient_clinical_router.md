# Fields for `Routers.doctor_patient_clinical_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0056 GET `/doctor/patients/{patient_id}/notes`

Function `get_patient_notes` in `Routers.doctor_patient_clinical_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | path | True | False | type=integer; minimum=1 |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |
| `from_date` | query | False | True | untyped in OpenAPI |
| `to_date` | query | False | True | untyped in OpenAPI |

## API-0057 GET `/doctor/patients/{patient_id}/vitals`

Function `get_patient_vitals` in `Routers.doctor_patient_clinical_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | path | True | False | type=integer; minimum=1 |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |
| `from_date` | query | False | True | untyped in OpenAPI |
| `to_date` | query | False | True | untyped in OpenAPI |


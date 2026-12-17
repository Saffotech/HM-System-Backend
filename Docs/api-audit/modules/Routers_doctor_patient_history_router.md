# Fields for `Routers.doctor_patient_history_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0058 GET `/patients`

Function `get_patients` in `Routers.doctor_patient_history_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `filter_date` | query | False | True | untyped in OpenAPI |
| `month` | query | False | True | untyped in OpenAPI |
| `year` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `encounter_type` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0059 GET `/patients/{patient_uid}`

Function `get_patient_details` in `Routers.doctor_patient_history_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_uid` | path | True | False | type=string |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |
| `encounter_type` | query | False | True | untyped in OpenAPI |


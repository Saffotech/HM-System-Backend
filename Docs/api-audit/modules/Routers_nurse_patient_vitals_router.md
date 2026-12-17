# Fields for `Routers.nurse_patient_vitals_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0225 GET `/nurse/vitals`

Function `get_all_vitals` in `Routers.nurse_patient_vitals_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |
| `allocated_only` | query | False | False | type=boolean |

## API-0226 POST `/nurse/vitals`

Function `create_vital` in `Routers.nurse_patient_vitals_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | body | False | True | untyped in OpenAPI |
| `patient_id` | body | False | True | untyped in OpenAPI |
| `temperature` | body | False | True | untyped in OpenAPI |
| `blood_pressure` | body | False | True | untyped in OpenAPI |
| `heart_rate` | body | False | True | untyped in OpenAPI |
| `respiratory_rate` | body | False | True | untyped in OpenAPI |
| `oxygen_saturation` | body | False | True | untyped in OpenAPI |
| `blood_sugar` | body | False | True | untyped in OpenAPI |
| `weight` | body | False | True | untyped in OpenAPI |
| `pain_level` | body | False | True | untyped in OpenAPI |
| `observation_notes` | body | False | True | untyped in OpenAPI |

## API-0227 GET `/nurse/vitals/search`

Function `search_vitals` in `Routers.nurse_patient_vitals_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | query | False | True | untyped in OpenAPI |
| `patient_uid` | query | False | True | untyped in OpenAPI |
| `appointment_id` | query | False | True | untyped in OpenAPI |
| `name` | query | False | True | untyped in OpenAPI |
| `phone` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `recorded_by` | query | False | True | untyped in OpenAPI |
| `from_date` | query | False | True | untyped in OpenAPI |
| `to_date` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |
| `allocated_only` | query | False | False | type=boolean |

## API-0228 GET `/nurse/vitals/{vital_id}`

Function `get_vital` in `Routers.nurse_patient_vitals_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `vital_id` | path | True | False | type=integer; minimum=1 |

## API-0229 PUT `/nurse/vitals/{vital_id}`

Function `update_vital` in `Routers.nurse_patient_vitals_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `vital_id` | path | True | False | type=integer; minimum=1 |
| `temperature` | body | False | True | untyped in OpenAPI |
| `blood_pressure` | body | False | True | untyped in OpenAPI |
| `heart_rate` | body | False | True | untyped in OpenAPI |
| `respiratory_rate` | body | False | True | untyped in OpenAPI |
| `oxygen_saturation` | body | False | True | untyped in OpenAPI |
| `blood_sugar` | body | False | True | untyped in OpenAPI |
| `weight` | body | False | True | untyped in OpenAPI |
| `pain_level` | body | False | True | untyped in OpenAPI |
| `observation_notes` | body | False | True | untyped in OpenAPI |


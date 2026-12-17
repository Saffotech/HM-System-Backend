# Fields for `Routers.nurse_medication_administration_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0209 POST `/nurse/medications/administer`

Function `administer_medication` in `Routers.nurse_medication_administration_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `prescription_item_id` | body | True | False | type=integer |
| `status` | body | True | False | type=string; enum=given,refused,missed,delayed |
| `remarks` | body | False | True | untyped in OpenAPI |
| `scheduled_time` | body | False | True | untyped in OpenAPI |

## API-0210 PUT `/nurse/medications/administer/{administration_id}`

Function `update_medication_administration` in `Routers.nurse_medication_administration_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `administration_id` | path | True | False | type=integer; minimum=1 |
| `status` | body | True | False | type=string; enum=given,refused,missed,delayed |
| `remarks` | body | False | True | untyped in OpenAPI |
| `scheduled_time` | body | False | True | untyped in OpenAPI |

## API-0211 GET `/nurse/medications/history`

Function `get_medication_history` in `Routers.nurse_medication_administration_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | query | False | True | untyped in OpenAPI |
| `patient_name` | query | False | True | untyped in OpenAPI |
| `patient_uid` | query | False | True | untyped in OpenAPI |
| `bed_number` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `from_date` | query | False | True | untyped in OpenAPI |
| `to_date` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0212 GET `/nurse/medications/history/{patient_id}`

Function `get_patient_medication_history` in `Routers.nurse_medication_administration_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | path | True | False | type=integer; minimum=1 |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0213 GET `/nurse/medications/patient/{patient_id}`

Function `get_patient_medications` in `Routers.nurse_medication_administration_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | path | True | False | type=integer; minimum=1 |

## API-0214 GET `/nurse/medications/patients`

Function `get_medication_patients` in `Routers.nurse_medication_administration_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | query | False | True | untyped in OpenAPI |
| `patient_name` | query | False | True | untyped in OpenAPI |
| `patient_uid` | query | False | True | untyped in OpenAPI |
| `bed_number` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |
| `allocated_only` | query | False | False | type=boolean |


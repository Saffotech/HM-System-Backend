# Fields for `Routers.doctor_prescription_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0062 POST `/prescriptions`

Function `create_prescription` in `Routers.doctor_prescription_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | body | False | True | untyped in OpenAPI |
| `admission_id` | body | False | True | untyped in OpenAPI |
| `diagnosis` | body | True | False | type=string |
| `notes` | body | False | True | untyped in OpenAPI |
| `items` | body | True | False | type=array; minItems=1 |
| `items[].medicine_name` | body | True | False | type=string |
| `items[].dosage` | body | True | False | type=string |
| `items[].frequency` | body | True | False | type=string |
| `items[].duration` | body | True | False | type=string; minLength=1; maxLength=50 |
| `items[].instructions` | body | False | True | untyped in OpenAPI |
| `items[].form` | body | False | True | untyped in OpenAPI |
| `items[].route` | body | False | True | untyped in OpenAPI |
| `items[].timing` | body | False | True | untyped in OpenAPI |
| `items[].quantity` | body | False | True | untyped in OpenAPI |

## API-0063 GET `/prescriptions/patient/{patient_id}`

Function `get_patient_prescriptions` in `Routers.doctor_prescription_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | path | True | False | type=integer |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0064 GET `/prescriptions/{prescription_id}`

Function `get_prescription_by_id` in `Routers.doctor_prescription_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `prescription_id` | path | True | False | type=integer |

## API-0065 PUT `/prescriptions/{prescription_id}`

Function `update_prescription` in `Routers.doctor_prescription_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `prescription_id` | path | True | False | type=integer |
| `appointment_id` | body | False | True | untyped in OpenAPI |
| `admission_id` | body | False | True | untyped in OpenAPI |
| `diagnosis` | body | True | False | type=string |
| `notes` | body | False | True | untyped in OpenAPI |
| `items` | body | True | False | type=array; minItems=1 |
| `items[].medicine_name` | body | True | False | type=string |
| `items[].dosage` | body | True | False | type=string |
| `items[].frequency` | body | True | False | type=string |
| `items[].duration` | body | True | False | type=string; minLength=1; maxLength=50 |
| `items[].instructions` | body | False | True | untyped in OpenAPI |
| `items[].form` | body | False | True | untyped in OpenAPI |
| `items[].route` | body | False | True | untyped in OpenAPI |
| `items[].timing` | body | False | True | untyped in OpenAPI |
| `items[].quantity` | body | False | True | untyped in OpenAPI |


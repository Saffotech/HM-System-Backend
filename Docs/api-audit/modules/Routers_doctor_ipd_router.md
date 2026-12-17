# Fields for `Routers.doctor_ipd_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0044 GET `/doctor/ipd-admissions`

Function `list_doctor_ipd_admissions` in `Routers.doctor_ipd_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `status` | query | False | True | untyped in OpenAPI |
| `from_date` | query | False | True | untyped in OpenAPI |
| `to_date` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0045 POST `/doctor/ipd-admissions/{admission_id}/consultations`

Function `save_doctor_ipd_consultation` in `Routers.doctor_ipd_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |
| `clinical` | body | False | False | type=object |
| `clinical.symptoms` | body | False | True | untyped in OpenAPI |
| `clinical.diagnosis` | body | False | True | untyped in OpenAPI |
| `clinical.notes` | body | False | True | untyped in OpenAPI |
| `clinical.follow_up_date` | body | False | True | untyped in OpenAPI |
| `prescription` | body | False | True | untyped in OpenAPI |
| `lab_orders` | body | False | False | type=array |
| `lab_orders[].test_name` | body | False | True | untyped in OpenAPI |
| `lab_orders[].lab_test_id` | body | False | True | untyped in OpenAPI |
| `lab_orders[].category` | body | False | True | untyped in OpenAPI |
| `lab_orders[].department_id` | body | False | True | untyped in OpenAPI |
| `lab_orders[].priority` | body | False | False | type=string; maxLength=50 |
| `lab_orders[].clinical_notes` | body | False | True | untyped in OpenAPI |
| `lab_orders[].is_repeat` | body | False | False | type=boolean |


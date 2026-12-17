# Fields for `Routers.doctor_lab_test_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0046 GET `/lab-tests`

Function `get_lab_tests` in `Routers.doctor_lab_test_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `search` | query | False | True | untyped in OpenAPI |
| `patient_id` | query | False | True | untyped in OpenAPI |
| `patient_uid` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer |
| `page_size` | query | False | False | type=integer |

## API-0047 POST `/lab-tests`

Function `create_lab_test` in `Routers.doctor_lab_test_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | body | False | True | untyped in OpenAPI |
| `admission_id` | body | False | True | untyped in OpenAPI |
| `lab_test_id` | body | False | True | untyped in OpenAPI |
| `test_name` | body | False | True | untyped in OpenAPI |
| `category` | body | False | True | untyped in OpenAPI |
| `department_id` | body | False | True | untyped in OpenAPI |
| `priority` | body | False | False | type=string; maxLength=50 |
| `clinical_notes` | body | False | True | untyped in OpenAPI |
| `is_repeat` | body | False | False | type=boolean |

## API-0048 PUT `/lab-tests/{test_id}`

Function `update_lab_test` in `Routers.doctor_lab_test_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `test_id` | path | True | False | type=integer |
| `lab_test_id` | body | False | True | untyped in OpenAPI |
| `test_name` | body | False | True | untyped in OpenAPI |
| `category` | body | False | True | untyped in OpenAPI |
| `department_id` | body | False | True | untyped in OpenAPI |
| `priority` | body | False | True | untyped in OpenAPI |
| `clinical_notes` | body | False | True | untyped in OpenAPI |

## API-0049 PATCH `/lab-tests/{test_id}/cancel`

Function `cancel_lab_test` in `Routers.doctor_lab_test_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `test_id` | path | True | False | type=integer |

## API-0050 GET `/lab-tests/{test_id}/report`

Function `get_doctor_lab_report` in `Routers.doctor_lab_test_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `test_id` | path | True | False | type=integer |

## API-0051 GET `/lab-tests/{test_id}/report/file`

Function `get_doctor_lab_report_file` in `Routers.doctor_lab_test_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `test_id` | path | True | False | type=integer |


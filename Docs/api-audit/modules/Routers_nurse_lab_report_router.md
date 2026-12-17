# Fields for `Routers.nurse_lab_report_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0206 GET `/nurse/lab-reports`

Function `list_nurse_lab_reports` in `Routers.nurse_lab_report_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `search` | query | False | True | untyped in OpenAPI |
| `patient_id` | query | False | True | untyped in OpenAPI |
| `patient_uid` | query | False | True | untyped in OpenAPI |
| `patient_name` | query | False | True | untyped in OpenAPI |
| `test_name` | query | False | True | untyped in OpenAPI |
| `from_date` | query | False | True | untyped in OpenAPI |
| `to_date` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |
| `allocated_only` | query | False | False | type=boolean |
| `assignment_date` | query | False | True | untyped in OpenAPI |
| `shift_name` | query | False | True | untyped in OpenAPI |

## API-0207 GET `/nurse/lab-reports/{report_id}`

Function `get_nurse_lab_report` in `Routers.nurse_lab_report_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `report_id` | path | True | False | type=integer; minimum=1 |
| `allocated_only` | query | False | False | type=boolean |
| `assignment_date` | query | False | True | untyped in OpenAPI |
| `shift_name` | query | False | True | untyped in OpenAPI |

## API-0208 GET `/nurse/lab-reports/{report_id}/file`

Function `download_nurse_lab_report_file` in `Routers.nurse_lab_report_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `report_id` | path | True | False | type=integer; minimum=1 |
| `allocated_only` | query | False | False | type=boolean |
| `assignment_date` | query | False | True | untyped in OpenAPI |
| `shift_name` | query | False | True | untyped in OpenAPI |


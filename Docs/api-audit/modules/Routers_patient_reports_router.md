# Fields for `Routers.patient_reports_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0323 GET `/patient/reports/lab`

Function `list_lab_reports` in `Routers.patient_reports_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0324 GET `/patient/reports/lab/{report_id}`

Function `get_lab_report` in `Routers.patient_reports_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `report_id` | path | True | False | type=integer |

## API-0325 GET `/patient/reports/lab/{report_id}/file`

Function `download_lab_report_file` in `Routers.patient_reports_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `report_id` | path | True | False | type=integer |

## API-0326 GET `/patient/reports/prescriptions`

Function `list_prescriptions` in `Routers.patient_reports_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0327 GET `/patient/reports/summary`

Function `reports_summary` in `Routers.patient_reports_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0328 GET `/patient/reports/uploads`

Function `list_my_uploads` in `Routers.patient_reports_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0329 POST `/patient/reports/uploads`

Function `upload_my_report` in `Routers.patient_reports_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `title` | body | True | False | type=string |
| `notes` | body | False | True | untyped in OpenAPI |
| `file` | body | True | False | type=string |

## API-0330 DELETE `/patient/reports/uploads/{report_id}`

Function `delete_my_upload` in `Routers.patient_reports_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `report_id` | path | True | False | type=integer |

## API-0331 GET `/patient/reports/uploads/{report_id}`

Function `get_my_upload` in `Routers.patient_reports_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `report_id` | path | True | False | type=integer |

## API-0332 GET `/patient/reports/uploads/{report_id}/file`

Function `download_my_upload_file` in `Routers.patient_reports_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `report_id` | path | True | False | type=integer |


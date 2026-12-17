# Fields for `Routers.lab_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0123 GET `/lab/dashboard`

Function `dashboard` in `Routers.lab_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0124 GET `/lab/orders`

Function `list_orders` in `Routers.lab_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `status` | query | False | True | untyped in OpenAPI |
| `priority` | query | False | True | untyped in OpenAPI |
| `category` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `doctor_id` | query | False | True | untyped in OpenAPI |
| `patient_id` | query | False | True | untyped in OpenAPI |
| `patient_uid` | query | False | True | untyped in OpenAPI |
| `from_date` | query | False | True | untyped in OpenAPI |
| `to_date` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer |
| `page_size` | query | False | False | type=integer |

## API-0125 GET `/lab/orders/{order_id}`

Function `order_detail` in `Routers.lab_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `order_id` | path | True | False | type=integer |

## API-0126 PATCH `/lab/orders/{order_id}/complete`

Function `complete_test` in `Routers.lab_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `order_id` | path | True | False | type=integer |

## API-0127 PATCH `/lab/orders/{order_id}/processing`

Function `processing` in `Routers.lab_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `order_id` | path | True | False | type=integer |

## API-0128 POST `/lab/orders/{order_id}/report`

Function `create_report` in `Routers.lab_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `order_id` | path | True | False | type=integer |
| `sample_collected_at` | body | False | True | untyped in OpenAPI |
| `test_performed_at` | body | False | True | untyped in OpenAPI |
| `report_file` | body | False | True | untyped in OpenAPI |
| `remarks` | body | False | True | untyped in OpenAPI |
| `parameters` | body | False | False | type=array |
| `parameters[].parameter_name` | body | True | False | type=string; minLength=1; maxLength=255 |
| `parameters[].value` | body | False | True | untyped in OpenAPI |
| `parameters[].unit` | body | False | True | untyped in OpenAPI |
| `parameters[].normal_range` | body | False | True | untyped in OpenAPI |
| `parameters[].flag` | body | False | True | untyped in OpenAPI |

## API-0129 PATCH `/lab/orders/{order_id}/sample-collected`

Function `sample_collected` in `Routers.lab_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `order_id` | path | True | False | type=integer |

## API-0130 POST `/lab/orders/{order_id}/upload-file`

Function `upload_lab_report_file` in `Routers.lab_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `order_id` | path | True | False | type=integer |
| `file` | body | True | False | type=string |

## API-0131 GET `/lab/reports`

Function `reports` in `Routers.lab_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `search` | query | False | True | untyped in OpenAPI |
| `patient_id` | query | False | True | untyped in OpenAPI |
| `patient_uid` | query | False | True | untyped in OpenAPI |
| `patient_name` | query | False | True | untyped in OpenAPI |
| `test_name` | query | False | True | untyped in OpenAPI |
| `source` | query | False | True | untyped in OpenAPI |
| `from_date` | query | False | True | untyped in OpenAPI |
| `to_date` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer |
| `page_size` | query | False | False | type=integer |

## API-0132 GET `/lab/reports/{report_id}`

Function `report_detail` in `Routers.lab_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `report_id` | path | True | False | type=integer |

## API-0133 GET `/lab/reports/{report_id}/file`

Function `view_report_file` in `Routers.lab_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `report_id` | path | True | False | type=integer |


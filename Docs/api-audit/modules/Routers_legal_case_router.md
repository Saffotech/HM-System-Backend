# Fields for `Routers.legal_case_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0153 GET `/platform/legal/cases`

Function `read_cases` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0154 GET `/platform/legal/cases/{case_id}`

Function `read_case` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |

## API-0155 POST `/platform/legal/cases/{case_id}/advance`

Function `record_advance` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |

## API-0156 PATCH `/platform/legal/cases/{case_id}/checklist`

Function `update_checklist` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |
| `items` | body | True | False | type=array |
| `items[].id` | body | True | False | type=integer |
| `items[].status` | body | True | False | type=string; enum=Pending,Verified,Issue Found,Not applicable |
| `items[].note` | body | False | True | untyped in OpenAPI |

## API-0157 POST `/platform/legal/cases/{case_id}/decision`

Function `record_decision` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |
| `status` | body | True | False | type=string; enum=Approved,Conditionally Approved,Changes Requested,Rejected |
| `reason` | body | True | False | type=string; maxLength=2000 |
| `condition` | body | False | True | untyped in OpenAPI |
| `condition_owner` | body | False | True | untyped in OpenAPI |

## API-0158 POST `/platform/legal/cases/{case_id}/documents`

Function `upload_document` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |
| `category` | body | True | False | type=string |
| `file` | body | True | False | type=string |

## API-0159 GET `/platform/legal/cases/{case_id}/documents/{document_id}`

Function `read_document` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |
| `document_id` | path | True | False | type=integer |

## API-0160 POST `/platform/legal/cases/{case_id}/documents/{document_id}/request-changes`

Function `request_document_changes` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |
| `document_id` | path | True | False | type=integer |
| `remarks` | query | False | True | untyped in OpenAPI |

## API-0161 POST `/platform/legal/cases/{case_id}/documents/{document_id}/verify`

Function `verify_document` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |
| `document_id` | path | True | False | type=integer |

## API-0162 POST `/platform/legal/cases/{case_id}/escalation`

Function `record_escalation` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |
| `status` | body | True | False | type=string; enum=Approved,Rejected |

## API-0163 POST `/platform/legal/cases/{case_id}/escalation/request`

Function `ask_for_escalation` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |

## API-0164 PATCH `/platform/legal/cases/{case_id}/finance`

Function `update_finance` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |
| `discount` | body | True | False | type=integer; minimum=0.0; maximum=100.0 |
| `standard_price` | body | False | False | type=integer; minimum=0.0; maximum=10000000.0 |
| `years` | body | False | False | type=integer; minimum=1.0; maximum=10.0 |
| `implementation_fee` | body | False | False | type=integer; minimum=0.0; maximum=10000000.0 |
| `training_fee` | body | False | False | type=integer; minimum=0.0; maximum=10000000.0 |
| `tax_percent` | body | False | False | type=integer; minimum=0.0; maximum=100.0 |
| `advance_percent` | body | False | False | type=integer; minimum=0.0; maximum=100.0 |
| `credit_days` | body | False | False | type=integer; minimum=0.0; maximum=365.0 |
| `frequency` | body | False | False | type=string; enum=Annual,Half-yearly,Quarterly,Monthly |
| `modules` | body | False | True | untyped in OpenAPI |
| `gstin` | body | False | True | untyped in OpenAPI |
| `po_required` | body | False | False | type=string; enum=Yes,No |
| `invoice_email` | body | False | True | untyped in OpenAPI |

## API-0165 POST `/platform/legal/cases/{case_id}/payment-confirmation`

Function `record_advance` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |

## API-0166 POST `/platform/legal/cases/{case_id}/resubmit`

Function `resubmit` in `Routers.legal_case_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |


# Fields for `client_documents.Routers.document_request_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0391 POST `/platform/legal/cases/{case_id}/additional-document-requests`

Function `request_additional` in `client_documents.Routers.document_request_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |
| `confirm_live_recipient` | body | False | False | type=boolean |
| `expected_recipient_email` | body | False | True | untyped in OpenAPI |
| `codes` | body | True | False | type=array |

## API-0392 GET `/platform/legal/cases/{case_id}/document-requests`

Function `history` in `client_documents.Routers.document_request_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |

## API-0393 POST `/platform/legal/cases/{case_id}/document-requests`

Function `request_documents` in `client_documents.Routers.document_request_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |

## API-0394 POST `/platform/legal/cases/{case_id}/document-requests/{request_id}/revoke`

Function `revoke` in `client_documents.Routers.document_request_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |
| `request_id` | path | True | False | type=integer |

## API-0395 POST `/platform/legal/cases/{case_id}/resubmission-requests`

Function `request_resubmission` in `client_documents.Routers.document_request_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `case_id` | path | True | False | type=integer |
| `confirm_live_recipient` | body | False | False | type=boolean |
| `expected_recipient_email` | body | False | True | untyped in OpenAPI |
| `document_ids` | body | False | False | type=array |


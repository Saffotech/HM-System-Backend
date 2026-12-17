# Fields for `client_documents.Routers.document_type_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0396 GET `/platform/document-types`

Function `list_types` in `client_documents.Routers.document_type_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `requirement_type` | query | False | True | untyped in OpenAPI |
| `active` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0397 POST `/platform/document-types`

Function `create_type` in `client_documents.Routers.document_type_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `code` | body | True | False | type=string; minLength=3; maxLength=80 |
| `name` | body | True | False | type=string; minLength=3; maxLength=200 |
| `description` | body | False | True | untyped in OpenAPI |
| `requirement_type` | body | True | False | type=string |
| `is_required` | body | False | False | type=boolean |
| `is_active` | body | False | False | type=boolean |
| `allowed_file_types` | body | True | False | type=array |
| `max_file_size_mb` | body | False | False | type=integer; minimum=1.0; maximum=5.0 |
| `display_order` | body | False | False | type=integer |

## API-0398 GET `/platform/document-types/{type_id}`

Function `read_type` in `client_documents.Routers.document_type_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `type_id` | path | True | False | type=integer |

## API-0399 PATCH `/platform/document-types/{type_id}`

Function `update_type` in `client_documents.Routers.document_type_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `type_id` | path | True | False | type=integer |
| `name` | body | False | True | untyped in OpenAPI |
| `description` | body | False | True | untyped in OpenAPI |
| `is_required` | body | False | True | untyped in OpenAPI |
| `allowed_file_types` | body | False | True | untyped in OpenAPI |
| `max_file_size_mb` | body | False | True | untyped in OpenAPI |
| `display_order` | body | False | True | untyped in OpenAPI |

## API-0400 PATCH `/platform/document-types/{type_id}/status`

Function `update_status` in `client_documents.Routers.document_type_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `type_id` | path | True | False | type=integer |
| `is_active` | body | True | False | type=boolean |


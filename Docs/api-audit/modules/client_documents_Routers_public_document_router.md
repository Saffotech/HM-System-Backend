# Fields for `client_documents.Routers.public_document_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0401 GET `/public/document-requests`

Function `read_request` in `client_documents.Routers.public_document_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0402 POST `/public/document-requests/submit`

Function `submit` in `client_documents.Routers.public_document_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0403 POST `/public/document-requests/uploads`

Function `upload` in `client_documents.Routers.public_document_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `item_id` | body | True | False | type=integer |
| `file` | body | True | False | type=string |


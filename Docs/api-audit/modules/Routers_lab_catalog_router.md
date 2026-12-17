# Fields for `Routers.lab_catalog_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0119 GET `/lab-catalog`

Function `list_lab_catalog` in `Routers.lab_catalog_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `active` | query | False | True | untyped in OpenAPI |
| `department_id` | query | False | True | untyped in OpenAPI |
| `page` | query | False | True | untyped in OpenAPI |
| `page_size` | query | False | True | untyped in OpenAPI |

## API-0120 POST `/lab-catalog`

Function `create_lab_catalog_test` in `Routers.lab_catalog_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `test_name` | body | True | False | type=string; minLength=1; maxLength=255 |
| `department_id` | body | True | False | type=integer |
| `price` | body | True | False | untyped in OpenAPI |

## API-0121 PATCH `/lab-catalog/{test_id}`

Function `update_lab_catalog_test` in `Routers.lab_catalog_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `test_id` | path | True | False | type=integer |
| `test_name` | body | False | True | untyped in OpenAPI |
| `department_id` | body | False | True | untyped in OpenAPI |
| `price` | body | False | True | untyped in OpenAPI |

## API-0122 PATCH `/lab-catalog/{test_id}/activate`

Function `activate_lab_catalog_test` in `Routers.lab_catalog_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `test_id` | path | True | False | type=integer |
| `active` | body | True | False | type=boolean |


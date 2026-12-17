# Fields for `Routers.departments_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0033 GET `/departments/`

Function `list_departments` in `Routers.departments_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `is_active` | query | False | True | untyped in OpenAPI |

## API-0034 POST `/departments/`

Function `create_department` in `Routers.departments_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `name` | body | True | False | type=string; minLength=1; maxLength=100 |
| `code` | body | False | True | untyped in OpenAPI |
| `description` | body | False | True | untyped in OpenAPI |
| `kind` | body | False | False | type=string; enum=doctor,lab |

## API-0035 GET `/departments/{department_id}`

Function `get_department` in `Routers.departments_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `department_id` | path | True | False | type=integer |

## API-0036 PATCH `/departments/{department_id}`

Function `update_department` in `Routers.departments_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `department_id` | path | True | False | type=integer |
| `name` | body | False | True | untyped in OpenAPI |
| `code` | body | False | True | untyped in OpenAPI |
| `description` | body | False | True | untyped in OpenAPI |
| `kind` | body | False | True | untyped in OpenAPI |
| `is_active` | body | False | True | untyped in OpenAPI |


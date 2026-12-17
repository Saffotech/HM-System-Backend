# Fields for `Routers.manager_users_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0185 GET `/users/`

Function `list_staff` in `Routers.manager_users_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `search` | query | False | True | untyped in OpenAPI |
| `role_id` | query | False | True | untyped in OpenAPI |
| `is_active` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0186 DELETE `/users/{user_id}`

Function `delete_staff` in `Routers.manager_users_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `user_id` | path | True | False | type=integer |

## API-0187 GET `/users/{user_id}`

Function `get_staff` in `Routers.manager_users_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `user_id` | path | True | False | type=integer |

## API-0188 PATCH `/users/{user_id}`

Function `update_staff` in `Routers.manager_users_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `user_id` | path | True | False | type=integer |
| `first_name` | body | False | True | untyped in OpenAPI |
| `last_name` | body | False | True | untyped in OpenAPI |
| `role_id` | body | False | True | untyped in OpenAPI |
| `department_id` | body | False | True | untyped in OpenAPI |
| `phone` | body | False | True | untyped in OpenAPI |
| `employee_id` | body | False | True | untyped in OpenAPI |
| `joining_date` | body | False | True | untyped in OpenAPI |
| `shift_name` | body | False | True | untyped in OpenAPI |
| `shift_start_time` | body | False | True | untyped in OpenAPI |
| `shift_end_time` | body | False | True | untyped in OpenAPI |
| `module_keys` | body | False | True | untyped in OpenAPI |

## API-0189 PATCH `/users/{user_id}/activate`

Function `activate_staff` in `Routers.manager_users_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `user_id` | path | True | False | type=integer |
| `is_active` | body | True | False | type=boolean |


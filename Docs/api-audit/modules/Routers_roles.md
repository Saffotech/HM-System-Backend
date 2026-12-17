# Fields for `Routers.roles`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0381 GET `/roles/`

Function `list_roles` in `Routers.roles`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0382 POST `/roles/`

Function `create_role` in `Routers.roles`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `name` | body | True | False | type=string |
| `description` | body | False | True | untyped in OpenAPI |

## API-0383 GET `/roles/permissions`

Function `list_permissions` in `Routers.roles`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0384 POST `/roles/permissions`

Function `create_permission` in `Routers.roles`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `name` | body | True | False | type=string |
| `description` | body | False | True | untyped in OpenAPI |

## API-0385 POST `/roles/{role_id}/permissions`

Function `assign_permissions` in `Routers.roles`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `role_id` | path | True | False | type=integer |
| `permission_ids` | body | True | False | type=array |


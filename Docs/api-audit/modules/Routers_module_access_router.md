# Fields for `Routers.module_access_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0190 GET `/modules/catalog`

Function `get_catalog` in `Routers.module_access_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0191 PUT `/modules/hospital`

Function `update_hospital_modules` in `Routers.module_access_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `modules` | body | True | False | type=array; minItems=1 |
| `modules[].key` | body | True | False | type=string |
| `modules[].enabled` | body | True | False | type=boolean |

## API-0192 GET `/modules/me`

Function `my_modules` in `Routers.module_access_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0193 PUT `/modules/me/active-department`

Function `put_my_active_department` in `Routers.module_access_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `module_key` | body | True | False | type=string |
| `department_id` | body | True | False | type=integer |

## API-0194 GET `/modules/staff/{user_id}`

Function `get_staff_modules` in `Routers.module_access_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `user_id` | path | True | False | type=integer |

## API-0195 PUT `/modules/staff/{user_id}`

Function `put_staff_modules` in `Routers.module_access_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `user_id` | path | True | False | type=integer |
| `module_keys` | body | False | False | type=array |
| `department_assignments` | body | False | True | untyped in OpenAPI |

## API-0196 DELETE `/modules/staff/{user_id}/{module_key}`

Function `revoke_staff_module` in `Routers.module_access_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `user_id` | path | True | False | type=integer |
| `module_key` | path | True | False | type=string |


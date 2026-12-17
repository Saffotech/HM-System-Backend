# Fields for `Routers.platform_admin_profile_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0351 POST `/platform/admin/password`

Function `update_password` in `Routers.platform_admin_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `current_password` | body | True | False | type=string |
| `new_password` | body | True | False | type=string; minLength=8; maxLength=128 |

## API-0352 GET `/platform/admin/profile`

Function `read_profile` in `Routers.platform_admin_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0353 PATCH `/platform/admin/profile`

Function `update_profile` in `Routers.platform_admin_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `phone` | body | False | True | untyped in OpenAPI |
| `phone_code` | body | False | True | untyped in OpenAPI |
| `address` | body | False | True | untyped in OpenAPI |
| `city` | body | False | True | untyped in OpenAPI |
| `state` | body | False | True | untyped in OpenAPI |
| `postal_code` | body | False | True | untyped in OpenAPI |
| `job_title` | body | False | True | untyped in OpenAPI |

## API-0354 DELETE `/platform/admin/profile/photo`

Function `remove_photo` in `Routers.platform_admin_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0355 POST `/platform/admin/profile/photo`

Function `upload_photo` in `Routers.platform_admin_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `file` | body | True | False | type=string |


# Fields for `Routers.admin_profile_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0009 GET `/admin/profile`

Function `get_admin_profile` in `Routers.admin_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0010 PUT `/admin/profile`

Function `update_admin_profile` in `Routers.admin_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `bio` | body | False | True | untyped in OpenAPI |
| `languages` | body | False | True | untyped in OpenAPI |
| `phone` | body | False | True | untyped in OpenAPI |
| `phone_code` | body | False | True | untyped in OpenAPI |
| `address` | body | False | True | untyped in OpenAPI |
| `date_of_birth` | body | False | True | untyped in OpenAPI |
| `gender` | body | False | True | untyped in OpenAPI |
| `emergency_contact` | body | False | True | untyped in OpenAPI |

## API-0011 DELETE `/admin/profile/image`

Function `delete_admin_profile_image` in `Routers.admin_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0012 POST `/admin/profile/image`

Function `upload_admin_profile_image` in `Routers.admin_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `file` | body | True | False | type=string |


# Fields for `Routers.manager_profile_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0176 GET `/manager/profile`

Function `get_manager_profile` in `Routers.manager_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0177 PUT `/manager/profile`

Function `update_manager_profile` in `Routers.manager_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `qualification` | body | False | True | untyped in OpenAPI |
| `experience_years` | body | False | True | untyped in OpenAPI |
| `bio` | body | False | True | untyped in OpenAPI |
| `languages` | body | False | True | untyped in OpenAPI |
| `phone` | body | False | True | untyped in OpenAPI |
| `phone_code` | body | False | True | untyped in OpenAPI |
| `address` | body | False | True | untyped in OpenAPI |
| `date_of_birth` | body | False | True | untyped in OpenAPI |
| `gender` | body | False | True | untyped in OpenAPI |
| `emergency_contact` | body | False | True | untyped in OpenAPI |

## API-0178 DELETE `/manager/profile/image`

Function `delete_manager_profile_image` in `Routers.manager_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0179 POST `/manager/profile/image`

Function `upload_manager_profile_image` in `Routers.manager_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `file` | body | True | False | type=string |


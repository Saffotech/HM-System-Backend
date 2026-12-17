# Fields for `Routers.pharmacist_profile_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0337 GET `/pharmacy/profile`

Function `get_pharmacist_profile` in `Routers.pharmacist_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0338 PUT `/pharmacy/profile`

Function `update_pharmacist_profile` in `Routers.pharmacist_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `qualification` | body | False | True | untyped in OpenAPI |
| `license_number` | body | False | True | untyped in OpenAPI |
| `experience_years` | body | False | True | untyped in OpenAPI |
| `bio` | body | False | True | untyped in OpenAPI |
| `languages` | body | False | True | untyped in OpenAPI |
| `phone` | body | False | True | untyped in OpenAPI |
| `phone_code` | body | False | True | untyped in OpenAPI |
| `address` | body | False | True | untyped in OpenAPI |
| `date_of_birth` | body | False | True | untyped in OpenAPI |
| `gender` | body | False | True | untyped in OpenAPI |
| `emergency_contact` | body | False | True | untyped in OpenAPI |

## API-0339 DELETE `/pharmacy/profile/image`

Function `delete_pharmacist_profile_image` in `Routers.pharmacist_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0340 POST `/pharmacy/profile/image`

Function `upload_pharmacist_profile_image` in `Routers.pharmacist_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `file` | body | True | False | type=string |


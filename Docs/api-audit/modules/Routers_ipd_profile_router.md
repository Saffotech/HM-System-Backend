# Fields for `Routers.ipd_profile_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0115 GET `/ipd/profile`

Function `get_ipd_profile` in `Routers.ipd_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0116 PUT `/ipd/profile`

Function `update_ipd_profile` in `Routers.ipd_profile_router`.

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

## API-0117 DELETE `/ipd/profile/image`

Function `delete_ipd_profile_image` in `Routers.ipd_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0118 POST `/ipd/profile/image`

Function `upload_ipd_profile_image` in `Routers.ipd_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `file` | body | True | False | type=string |


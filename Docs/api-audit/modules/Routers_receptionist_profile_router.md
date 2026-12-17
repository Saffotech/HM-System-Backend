# Fields for `Routers.receptionist_profile_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0366 GET `/receptionist/profile`

Function `get_receptionist_profile` in `Routers.receptionist_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0367 PUT `/receptionist/profile`

Function `update_receptionist_profile` in `Routers.receptionist_profile_router`.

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

## API-0368 DELETE `/receptionist/profile/image`

Function `delete_receptionist_profile_image` in `Routers.receptionist_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0369 POST `/receptionist/profile/image`

Function `upload_receptionist_profile_image` in `Routers.receptionist_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `file` | body | True | False | type=string |


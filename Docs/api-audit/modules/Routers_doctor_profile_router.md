# Fields for `Routers.doctor_profile_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0066 GET `/doctor/profile`

Function `get_doctor_profile` in `Routers.doctor_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0067 PUT `/doctor/profile`

Function `update_doctor_profile` in `Routers.doctor_profile_router`.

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

## API-0068 DELETE `/doctor/profile/image`

Function `delete_doctor_profile_image` in `Routers.doctor_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0069 POST `/doctor/profile/image`

Function `upload_doctor_profile_image` in `Routers.doctor_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `file` | body | True | False | type=string |


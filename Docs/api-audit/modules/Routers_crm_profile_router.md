# Fields for `Routers.crm_profile_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0027 POST `/crm/account/password`

Function `update_password` in `Routers.crm_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `current_password` | body | True | False | type=string |
| `new_password` | body | True | False | type=string; minLength=8; maxLength=128 |

## API-0028 GET `/crm/account/profile`

Function `read_profile` in `Routers.crm_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0029 PATCH `/crm/account/profile`

Function `update_profile` in `Routers.crm_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `phone` | body | False | True | untyped in OpenAPI |
| `phone_code` | body | False | True | untyped in OpenAPI |
| `address` | body | False | True | untyped in OpenAPI |
| `city` | body | False | True | untyped in OpenAPI |
| `state` | body | False | True | untyped in OpenAPI |
| `postal_code` | body | False | True | untyped in OpenAPI |
| `job_title` | body | False | True | untyped in OpenAPI |

## API-0030 DELETE `/crm/account/profile/photo`

Function `remove_photo` in `Routers.crm_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0031 POST `/crm/account/profile/photo`

Function `upload_photo` in `Routers.crm_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `file` | body | True | False | type=string |


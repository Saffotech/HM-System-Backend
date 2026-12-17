# Fields for `Routers.legal_finance_profile_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0167 POST `/legal-finance/account/password`

Function `update_password` in `Routers.legal_finance_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `current_password` | body | True | False | type=string |
| `new_password` | body | True | False | type=string; minLength=8; maxLength=128 |

## API-0168 GET `/legal-finance/account/profile`

Function `read_profile` in `Routers.legal_finance_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0169 PATCH `/legal-finance/account/profile`

Function `update_profile` in `Routers.legal_finance_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `phone` | body | False | True | untyped in OpenAPI |
| `phone_code` | body | False | True | untyped in OpenAPI |
| `address` | body | False | True | untyped in OpenAPI |
| `city` | body | False | True | untyped in OpenAPI |
| `state` | body | False | True | untyped in OpenAPI |
| `postal_code` | body | False | True | untyped in OpenAPI |
| `job_title` | body | False | True | untyped in OpenAPI |

## API-0170 DELETE `/legal-finance/account/profile/photo`

Function `remove_photo` in `Routers.legal_finance_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0171 POST `/legal-finance/account/profile/photo`

Function `upload_photo` in `Routers.legal_finance_profile_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `file` | body | True | False | type=string |


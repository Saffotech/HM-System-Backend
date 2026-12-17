# Fields for `Routers.auth`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0017 POST `/auth/change-password`

Function `change_password` in `Routers.auth`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `current_password` | body | True | False | type=string |
| `new_password` | body | True | False | type=string; minLength=8; maxLength=72 |

## API-0018 POST `/auth/forgot-password`

Function `forgot_password` in `Routers.auth`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `email` | body | True | False | type=string; format=email |

## API-0019 POST `/auth/forgot-password/confirm`

Function `confirm_forgot_password` in `Routers.auth`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `verification_token` | body | True | False | type=string; minLength=20; maxLength=200 |
| `password` | body | True | False | type=string; minLength=8; maxLength=72 |
| `confirm_password` | body | True | False | type=string; minLength=8; maxLength=72 |

## API-0020 POST `/auth/forgot-password/verify`

Function `verify_forgot_password` in `Routers.auth`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `email` | body | True | False | type=string; format=email |
| `otp` | body | True | False | type=string; minLength=6; maxLength=6 |

## API-0021 POST `/auth/login`

Function `login` in `Routers.auth`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `email` | body | True | False | type=string; format=email |
| `password` | body | True | False | type=string |

## API-0022 POST `/auth/logout`

Function `logout` in `Routers.auth`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0023 GET `/auth/me`

Function `get_me` in `Routers.auth`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0024 POST `/auth/patient/register`

Function `register_patient` in `Routers.auth`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `first_name` | body | True | False | type=string; minLength=1; maxLength=100 |
| `last_name` | body | False | True | untyped in OpenAPI |
| `phone` | body | True | False | type=string; minLength=10; maxLength=15 |
| `email` | body | True | False | type=string; format=email |
| `password` | body | True | False | type=string; minLength=8; maxLength=72 |
| `date_of_birth` | body | True | False | type=string; format=date |
| `gender` | body | True | False | type=integer; minimum=1.0; maximum=4.0 |
| `aadhaar_number` | body | True | False | type=string; minLength=12; maxLength=12; pattern=^\d{12}$ |
| `address` | body | False | True | untyped in OpenAPI |
| `state` | body | False | True | untyped in OpenAPI |
| `blood_group` | body | False | True | untyped in OpenAPI |
| `allergies` | body | False | True | untyped in OpenAPI |
| `insurance_policy_no` | body | False | True | untyped in OpenAPI |
| `emergency_contact_name` | body | False | True | untyped in OpenAPI |
| `emergency_contact_phone` | body | False | True | untyped in OpenAPI |
| `emergency_contact_relation` | body | False | True | untyped in OpenAPI |
| `hospital_code` | body | True | False | type=string; minLength=1; maxLength=50 |

## API-0025 POST `/auth/refresh`

Function `refresh_tokens` in `Routers.auth`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `refresh_token` | body | True | False | type=string |

## API-0026 POST `/auth/register`

Function `register` in `Routers.auth`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `first_name` | body | True | False | type=string; maxLength=100 |
| `last_name` | body | False | True | untyped in OpenAPI |
| `email` | body | True | False | type=string; format=email |
| `password` | body | True | False | type=string; minLength=8 |
| `role_id` | body | True | False | type=integer |
| `department_id` | body | False | True | untyped in OpenAPI |
| `phone` | body | False | True | untyped in OpenAPI |
| `specialization` | body | False | True | untyped in OpenAPI |
| `gender` | body | False | True | untyped in OpenAPI |
| `date_of_birth` | body | False | True | untyped in OpenAPI |
| `emergency_contact_phone` | body | False | True | untyped in OpenAPI |
| `medical_license_number` | body | False | True | untyped in OpenAPI |
| `consultation_fee` | body | False | True | untyped in OpenAPI |
| `module_keys` | body | False | True | untyped in OpenAPI |


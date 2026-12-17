# Fields for `Routers.registration_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0378 GET `/platform/registrations`

Function `read_registrations` in `Routers.registration_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `status` | query | False | False | type=string |

## API-0379 GET `/platform/registrations/{lead_id}`

Function `read_registration` in `Routers.registration_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `lead_id` | path | True | False | type=integer |

## API-0380 POST `/platform/registrations/{lead_id}/register`

Function `register_hospital_from_lead` in `Routers.registration_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `lead_id` | path | True | False | type=integer |
| `code` | body | True | False | type=string; minLength=3; maxLength=12 |
| `address` | body | True | False | type=string; minLength=1 |
| `pincode` | body | True | False | type=string; minLength=4; maxLength=10 |
| `admin_password` | body | True | False | type=string; minLength=8 |
| `plan` | body | True | False | type=string; maxLength=50 |
| `billing_cycle` | body | True | False | type=string; maxLength=20 |
| `trial_period` | body | False | False | type=string; maxLength=20 |
| `tenant_status` | body | False | False | type=string; maxLength=20 |


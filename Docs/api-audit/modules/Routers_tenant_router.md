# Fields for `Routers.tenant_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0386 GET `/tenants`

Function `list_hospitals` in `Routers.tenant_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0387 POST `/tenants`

Function `register_hospital` in `Routers.tenant_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `name` | body | True | False | type=string; maxLength=200 |
| `code` | body | True | False | type=string; maxLength=50 |
| `hospital_type` | body | True | False | type=string; maxLength=50 |
| `email` | body | True | False | type=string; format=email |
| `phone` | body | True | False | type=string; maxLength=30 |
| `address` | body | True | False | type=string |
| `city` | body | True | False | type=string; maxLength=100 |
| `state` | body | True | False | type=string; maxLength=100 |
| `pincode` | body | True | False | type=string; maxLength=20 |
| `admin_full_name` | body | True | False | type=string; maxLength=200 |
| `admin_email` | body | True | False | type=string; format=email |
| `admin_phone` | body | True | False | type=string; maxLength=30 |
| `admin_password` | body | True | False | type=string; minLength=8 |
| `plan` | body | True | False | type=string; maxLength=50 |
| `billing_cycle` | body | True | False | type=string; maxLength=20 |
| `trial_period` | body | False | False | type=string; maxLength=20 |
| `tenant_status` | body | False | False | type=string; maxLength=20 |

## API-0388 GET `/tenants/{tenant_id}`

Function `get_hospital` in `Routers.tenant_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `tenant_id` | path | True | False | type=integer |

## API-0389 PATCH `/tenants/{tenant_id}`

Function `update_hospital` in `Routers.tenant_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `tenant_id` | path | True | False | type=integer |
| `name` | body | False | True | untyped in OpenAPI |
| `address` | body | False | True | untyped in OpenAPI |
| `phone` | body | False | True | untyped in OpenAPI |
| `plan` | body | False | True | untyped in OpenAPI |
| `billing_cycle` | body | False | True | untyped in OpenAPI |
| `subscription_renews_on` | body | False | True | untyped in OpenAPI |
| `subscription_amount` | body | False | True | untyped in OpenAPI |

## API-0390 PATCH `/tenants/{tenant_id}/active`

Function `set_hospital_active` in `Routers.tenant_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `tenant_id` | path | True | False | type=integer |
| `is_active` | body | True | False | type=boolean |


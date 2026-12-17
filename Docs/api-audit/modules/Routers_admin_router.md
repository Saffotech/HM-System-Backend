# Fields for `Routers.admin_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0013 GET `/admin/audit`

Function `list_audit_log` in `Routers.admin_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `search` | query | False | True | untyped in OpenAPI |
| `action` | query | False | True | untyped in OpenAPI |
| `actor_id` | query | False | True | untyped in OpenAPI |
| `date_from` | query | False | True | untyped in OpenAPI |
| `date_to` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0014 GET `/admin/letterhead`

Function `get_letterhead` in `Routers.admin_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0015 GET `/admin/settings`

Function `get_hospital_settings` in `Routers.admin_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0016 PATCH `/admin/settings`

Function `update_hospital_settings` in `Routers.admin_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `name` | body | False | True | untyped in OpenAPI |
| `tagline` | body | False | True | untyped in OpenAPI |
| `address_line1` | body | False | True | untyped in OpenAPI |
| `address_line2` | body | False | True | untyped in OpenAPI |
| `city` | body | False | True | untyped in OpenAPI |
| `state` | body | False | True | untyped in OpenAPI |
| `pincode` | body | False | True | untyped in OpenAPI |
| `phone` | body | False | True | untyped in OpenAPI |
| `email` | body | False | True | untyped in OpenAPI |
| `website` | body | False | True | untyped in OpenAPI |
| `gstin` | body | False | True | untyped in OpenAPI |
| `pan` | body | False | True | untyped in OpenAPI |
| `registration_number` | body | False | True | untyped in OpenAPI |
| `default_registration_fee` | body | False | True | untyped in OpenAPI |
| `default_consultation_fee` | body | False | True | untyped in OpenAPI |
| `default_gst_percent` | body | False | True | untyped in OpenAPI |
| `currency` | body | False | True | untyped in OpenAPI |
| `timezone` | body | False | True | untyped in OpenAPI |


# Fields for `Routers.manager_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0182 GET `/admin-manager/dashboard`

Function `admin_dashboard` in `Routers.manager_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0183 GET `/admin-manager/settings/opd`

Function `get_admin_opd_settings` in `Routers.manager_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0184 PATCH `/admin-manager/settings/opd`

Function `update_admin_opd_settings` in `Routers.manager_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `delete_controls` | body | False | True | untyped in OpenAPI |
| `pricing` | body | False | True | untyped in OpenAPI |
| `discount_refund` | body | False | True | untyped in OpenAPI |
| `appointment_slots` | body | False | True | untyped in OpenAPI |
| `payment_modes` | body | False | True | untyped in OpenAPI |
| `admin_edit` | body | False | True | untyped in OpenAPI |


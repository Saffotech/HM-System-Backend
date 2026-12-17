# Fields for `Routers.platform_staff_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0359 GET `/platform/staff`

Function `list_staff` in `Routers.platform_staff_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0360 POST `/platform/staff`

Function `create_staff` in `Routers.platform_staff_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `first_name` | body | True | False | type=string; minLength=1; maxLength=100 |
| `last_name` | body | False | True | untyped in OpenAPI |
| `email` | body | True | False | type=string; format=email |
| `password` | body | True | False | type=string; minLength=8; maxLength=128 |
| `role` | body | True | False | type=string; enum=crm,accountant,legal_finance |


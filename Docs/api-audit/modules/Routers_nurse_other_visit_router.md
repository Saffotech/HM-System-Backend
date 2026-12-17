# Fields for `Routers.nurse_other_visit_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0224 GET `/nurse/other-visits/departments`

Function `list_departments` in `Routers.nurse_other_visit_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `search` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |


# Fields for `Routers.invoice_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0070 GET `/platform/invoices`

Function `read_invoices` in `Routers.invoice_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `status` | query | False | False | type=string |
| `tenant_id` | query | False | True | untyped in OpenAPI |
| `due` | query | False | False | type=string |

## API-0071 POST `/platform/invoices/{invoice_id}/payments`

Function `pay_invoice` in `Routers.invoice_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `invoice_id` | path | True | False | type=integer |
| `amount` | body | True | False | type=integer |
| `method` | body | True | False | type=string |
| `reference` | body | False | True | untyped in OpenAPI |
| `paid_at` | body | True | False | type=string; format=date |
| `notes` | body | False | True | untyped in OpenAPI |


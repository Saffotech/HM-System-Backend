# Fields for `Routers.pharmacy`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0341 POST `/pharmacy/dispense/{prescription_id}`

Function `dispense_prescription` in `Routers.pharmacy`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `prescription_id` | path | True | False | type=integer |
| `items` | body | True | False | type=array; minItems=1 |
| `items[].prescription_item_id` | body | True | False | type=integer |
| `items[].quantity_dispensed` | body | True | False | type=integer |
| `items[].amount` | body | True | False | type=number; minimum=0.0 |
| `remarks` | body | False | True | untyped in OpenAPI |
| `batch_number` | body | False | True | untyped in OpenAPI |

## API-0342 GET `/pharmacy/history`

Function `dispense_history` in `Routers.pharmacy`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |
| `date_from` | query | False | True | untyped in OpenAPI |
| `date_to` | query | False | True | untyped in OpenAPI |
| `prescription_id` | query | False | True | untyped in OpenAPI |

## API-0343 GET `/pharmacy/prescriptions`

Function `list_pharmacy_prescriptions` in `Routers.pharmacy`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `status` | query | False | False | type=string |
| `search` | query | False | True | untyped in OpenAPI |

## API-0344 GET `/pharmacy/prescriptions/{prescription_id}`

Function `get_pharmacy_prescription` in `Routers.pharmacy`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `prescription_id` | path | True | False | type=integer |


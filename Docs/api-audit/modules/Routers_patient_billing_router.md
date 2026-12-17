# Fields for `Routers.patient_billing_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0303 GET `/patient/billing/bills`

Function `list_bills` in `Routers.patient_billing_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0304 GET `/patient/billing/insurance-claims`

Function `list_insurance_claims` in `Routers.patient_billing_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0305 GET `/patient/billing/ipd/{bill_id}/invoice`

Function `ipd_invoice` in `Routers.patient_billing_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `bill_id` | path | True | False | type=integer |

## API-0306 GET `/patient/billing/opd/{visit_id}/invoice`

Function `opd_invoice` in `Routers.patient_billing_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `visit_id` | path | True | False | type=integer |

## API-0307 POST `/patient/billing/opd/{visit_id}/pay`

Function `pay_opd_bill` in `Routers.patient_billing_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `visit_id` | path | True | False | type=integer |
| `payment_mode` | body | False | False | type=string |
| `paid_amount` | body | True | False | type=number |
| `transaction_reference` | body | False | True | untyped in OpenAPI |

## API-0308 GET `/patient/billing/payments`

Function `list_payments` in `Routers.patient_billing_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0309 GET `/patient/billing/summary`

Function `billing_summary` in `Routers.patient_billing_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |


# Fields for `Routers.ipd_insurance_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0101 GET `/ipd/insurance/admissions/{admission_id}`

Function `get_admission_insurance` in `Routers.ipd_insurance_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |

## API-0102 PUT `/ipd/insurance/admissions/{admission_id}`

Function `update_admission_insurance` in `Routers.ipd_insurance_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |
| `insurer` | body | False | True | untyped in OpenAPI |
| `policyNo` | body | False | True | untyped in OpenAPI |
| `policyHolder` | body | False | True | untyped in OpenAPI |
| `relationship` | body | False | True | untyped in OpenAPI |
| `memberId` | body | False | True | untyped in OpenAPI |
| `claimedAmount` | body | False | True | untyped in OpenAPI |
| `claimed` | body | False | True | untyped in OpenAPI |
| `estimateAmount` | body | False | True | untyped in OpenAPI |
| `policyStatus` | body | False | True | untyped in OpenAPI |
| `claimStatus` | body | False | True | untyped in OpenAPI |
| `approvedAmount` | body | False | True | untyped in OpenAPI |
| `availableSi` | body | False | True | untyped in OpenAPI |
| `rejectionReason` | body | False | True | untyped in OpenAPI |
| `reopenClaim` | body | False | True | untyped in OpenAPI |

## API-0103 GET `/ipd/insurance/bills`

Function `list_insurance_bills` in `Routers.ipd_insurance_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `search` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0104 GET `/ipd/insurance/claims/{claim_id}`

Function `get_insurance_claim` in `Routers.ipd_insurance_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `claim_id` | path | True | False | type=string |

## API-0105 PUT `/ipd/insurance/claims/{claim_id}`

Function `update_insurance_claim` in `Routers.ipd_insurance_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `claim_id` | path | True | False | type=string |
| `insurer` | body | False | True | untyped in OpenAPI |
| `policyNo` | body | False | True | untyped in OpenAPI |
| `policyHolder` | body | False | True | untyped in OpenAPI |
| `relationship` | body | False | True | untyped in OpenAPI |
| `memberId` | body | False | True | untyped in OpenAPI |
| `claimedAmount` | body | False | True | untyped in OpenAPI |
| `claimed` | body | False | True | untyped in OpenAPI |
| `estimateAmount` | body | False | True | untyped in OpenAPI |
| `policyStatus` | body | False | True | untyped in OpenAPI |
| `claimStatus` | body | False | True | untyped in OpenAPI |
| `approvedAmount` | body | False | True | untyped in OpenAPI |
| `availableSi` | body | False | True | untyped in OpenAPI |
| `rejectionReason` | body | False | True | untyped in OpenAPI |
| `reopenClaim` | body | False | True | untyped in OpenAPI |

## API-0106 POST `/ipd/insurance/claims/{claim_id}/payments/insurance`

Function `add_insurance_payment` in `Routers.ipd_insurance_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `claim_id` | path | True | False | type=string |
| `amount` | body | True | False | type=number |
| `paidAt` | body | False | True | untyped in OpenAPI |
| `reference` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |
| `mode` | body | False | True | untyped in OpenAPI |
| `idempotencyKey` | body | False | True | untyped in OpenAPI |

## API-0107 POST `/ipd/insurance/claims/{claim_id}/payments/patient`

Function `add_patient_payment` in `Routers.ipd_insurance_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `claim_id` | path | True | False | type=string |
| `amount` | body | True | False | type=number |
| `paidAt` | body | False | True | untyped in OpenAPI |
| `reference` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |
| `mode` | body | False | True | untyped in OpenAPI |
| `idempotencyKey` | body | False | True | untyped in OpenAPI |

## API-0108 GET `/ipd/insurance/patients`

Function `list_insurance_patients` in `Routers.ipd_insurance_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `search` | query | False | True | untyped in OpenAPI |
| `claim_type` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `ward` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0109 GET `/ipd/insurance/patients/{patient_key}`

Function `get_insurance_patient` in `Routers.ipd_insurance_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_key` | path | True | False | type=string; minLength=1 |

## API-0110 PUT `/ipd/insurance/patients/{patient_key}`

Function `update_insurance_patient` in `Routers.ipd_insurance_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_key` | path | True | False | type=string; minLength=1 |
| `insurer` | body | False | True | untyped in OpenAPI |
| `policyNo` | body | False | True | untyped in OpenAPI |
| `policyHolder` | body | False | True | untyped in OpenAPI |
| `relationship` | body | False | True | untyped in OpenAPI |
| `memberId` | body | False | True | untyped in OpenAPI |
| `claimedAmount` | body | False | True | untyped in OpenAPI |
| `claimed` | body | False | True | untyped in OpenAPI |
| `estimateAmount` | body | False | True | untyped in OpenAPI |
| `policyStatus` | body | False | True | untyped in OpenAPI |
| `claimStatus` | body | False | True | untyped in OpenAPI |
| `approvedAmount` | body | False | True | untyped in OpenAPI |
| `availableSi` | body | False | True | untyped in OpenAPI |
| `rejectionReason` | body | False | True | untyped in OpenAPI |
| `reopenClaim` | body | False | True | untyped in OpenAPI |


# Fields for `Routers.ipd`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0072 GET `/ipd/admissions`

Function `list_admissions` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `status` | query | False | True | untyped in OpenAPI |
| `ward` | query | False | True | untyped in OpenAPI |
| `doctor_id` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `admission_date` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0073 POST `/ipd/admissions`

Function `admit` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | body | True | False | type=integer |
| `bed_id` | body | True | False | type=integer |
| `doctor_id` | body | False | True | untyped in OpenAPI |
| `department_id` | body | False | True | untyped in OpenAPI |
| `admission_date` | body | False | True | untyped in OpenAPI |
| `diagnosis` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |
| `payment_mode` | body | False | True | untyped in OpenAPI |
| `self_pay_method` | body | False | True | untyped in OpenAPI |
| `insurance` | body | False | True | untyped in OpenAPI |

## API-0074 GET `/ipd/admissions/{admission_id}`

Function `admission_detail` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |

## API-0075 PUT `/ipd/admissions/{admission_id}`

Function `update_admission` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |
| `doctor_id` | body | False | True | untyped in OpenAPI |
| `department_id` | body | False | True | untyped in OpenAPI |
| `diagnosis` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |

## API-0076 GET `/ipd/admissions/{admission_id}/billing`

Function `admission_billing_bundle` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |

## API-0077 GET `/ipd/admissions/{admission_id}/billing/daily`

Function `admission_daily_billing` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |

## API-0078 PUT `/ipd/admissions/{admission_id}/billing/daily`

Function `update_admission_daily_billing` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |

## API-0079 GET `/ipd/admissions/{admission_id}/billing/final`

Function `admission_final_billing` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |

## API-0080 PUT `/ipd/admissions/{admission_id}/billing/final`

Function `update_admission_final_billing` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |

## API-0081 POST `/ipd/admissions/{admission_id}/care-team`

Function `add_care_team_doctor` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |
| `doctor_id` | body | True | False | type=integer |
| `department_id` | body | True | False | type=integer |

## API-0082 DELETE `/ipd/admissions/{admission_id}/care-team/{doctor_id}`

Function `remove_care_team_doctor` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |
| `doctor_id` | path | True | False | type=integer |

## API-0083 POST `/ipd/admissions/{admission_id}/discharge`

Function `discharge` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |
| `force` | body | False | False | type=boolean |
| `notes` | body | False | True | untyped in OpenAPI |

## API-0084 POST `/ipd/admissions/{admission_id}/visits`

Function `add_visit` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |
| `doctor_id` | body | True | False | type=integer |
| `charge` | body | False | True | untyped in OpenAPI |
| `visited_at` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |

## API-0085 GET `/ipd/beds`

Function `list_beds` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `ward` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |

## API-0086 POST `/ipd/beds/transfer`

Function `transfer_bed` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | body | False | True | untyped in OpenAPI |
| `from_bed_id` | body | False | True | untyped in OpenAPI |
| `new_bed_id` | body | True | False | type=integer |

## API-0087 GET `/ipd/beds/wards`

Function `bed_wards` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0088 POST `/ipd/billing/generate`

Function `generate_bill` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | body | True | False | type=integer |
| `extra_items` | body | False | False | type=array |
| `extra_items[].description` | body | True | False | type=string |
| `extra_items[].qty` | body | False | False | type=integer; minimum=1.0 |
| `extra_items[].unit_price` | body | True | False | type=number; minimum=0.0 |
| `extra_items[].item_type` | body | False | False | type=string |
| `extra_items[].reason` | body | False | True | untyped in OpenAPI |
| `gst_percent` | body | False | True | untyped in OpenAPI |
| `pay_later` | body | False | False | type=boolean |
| `payment_mode` | body | False | True | untyped in OpenAPI |
| `amount_received` | body | False | False | type=number |
| `transaction_reference` | body | False | True | untyped in OpenAPI |

## API-0089 GET `/ipd/billing/preview/{admission_id}`

Function `bill_preview` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `admission_id` | path | True | False | type=integer |

## API-0090 GET `/ipd/billing/running`

Function `running_bills` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0091 GET `/ipd/billing/{bill_id}/invoice`

Function `get_bill_invoice` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `bill_id` | path | True | False | type=integer |

## API-0092 POST `/ipd/billing/{bill_id}/pay`

Function `pay_bill` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `bill_id` | path | True | False | type=integer |
| `amount` | body | True | False | type=number |
| `payment_mode` | body | True | False | type=string |
| `transaction_reference` | body | False | True | untyped in OpenAPI |

## API-0093 GET `/ipd/dashboard`

Function `dashboard` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0094 GET `/ipd/patients`

Function `list_patients` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `status` | query | False | True | untyped in OpenAPI |
| `ward` | query | False | True | untyped in OpenAPI |
| `doctor_id` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `admission_date` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0095 POST `/ipd/patients/register`

Function `register_patient` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `first_name` | body | True | False | type=string; maxLength=100 |
| `phone` | body | True | False | type=string; maxLength=15 |
| `last_name` | body | False | True | untyped in OpenAPI |
| `gender` | body | False | True | untyped in OpenAPI |
| `blood_group` | body | False | True | untyped in OpenAPI |
| `date_of_birth` | body | False | True | untyped in OpenAPI |
| `address` | body | False | True | untyped in OpenAPI |
| `state` | body | False | True | untyped in OpenAPI |
| `aadhaar_number` | body | True | False | type=string; minLength=12; maxLength=12; pattern=^\d{12}$ |
| `email` | body | True | False | type=string; minLength=3; maxLength=255 |
| `emergency_contact_name` | body | False | True | untyped in OpenAPI |
| `emergency_contact_phone` | body | False | True | untyped in OpenAPI |
| `allergies` | body | False | True | untyped in OpenAPI |
| `insurance_policy_no` | body | False | True | untyped in OpenAPI |

## API-0096 GET `/ipd/patients/{patient_id}/billing-history`

Function `patient_billing_history` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | path | True | False | type=integer |
| `admission_id` | query | False | True | untyped in OpenAPI |
| `record_type` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `from_date` | query | False | True | untyped in OpenAPI |
| `to_date` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0097 GET `/ipd/payments/history`

Function `payments_history` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `search` | query | False | True | untyped in OpenAPI |
| `payment_mode` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0098 GET `/ipd/pricing`

Function `get_pricing` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0099 GET `/ipd/reference/departments`

Function `reference_departments` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0100 GET `/ipd/reference/doctors/{department_id}`

Function `reference_doctors` in `Routers.ipd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `department_id` | path | True | False | type=integer |


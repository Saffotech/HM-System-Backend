# Fields for `Routers.opd`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0256 GET `/opd/appointments`

Function `list_appointments` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | query | False | True | untyped in OpenAPI |
| `doctor_id` | query | False | True | untyped in OpenAPI |
| `department_id` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `list_filter` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `date` | query | False | True | untyped in OpenAPI |
| `date_from` | query | False | True | untyped in OpenAPI |
| `date_to` | query | False | True | untyped in OpenAPI |
| `sort` | query | False | True | untyped in OpenAPI |
| `order` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0257 POST `/opd/appointments`

Function `book_appointment` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | body | True | False | type=integer |
| `doctor_id` | body | True | False | type=integer |
| `department_id` | body | True | False | type=integer |
| `scheduled_at` | body | True | False | type=string; format=date-time |
| `reason` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |
| `appointment_type` | body | False | False | type=string |

## API-0258 GET `/opd/appointments/doctor/{doctor_id}/slots`

Function `doctor_slots` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `doctor_id` | path | True | False | type=integer |
| `department_id` | query | True | False | type=integer |
| `date` | query | True | False | type=string |

## API-0259 DELETE `/opd/appointments/{appointment_id}`

Function `delete_appointment` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | path | True | False | type=integer |

## API-0260 PATCH `/opd/appointments/{appointment_id}`

Function `update_appointment` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | path | True | False | type=integer |
| `status` | body | False | True | untyped in OpenAPI |
| `scheduled_at` | body | False | True | untyped in OpenAPI |
| `notes` | body | False | True | untyped in OpenAPI |

## API-0261 POST `/opd/appointments/{appointment_id}/cancel`

Function `cancel_appointment` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | path | True | False | type=integer |

## API-0262 POST `/opd/appointments/{appointment_id}/ensure-bill`

Function `ensure_bill_for_appointment` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | path | True | False | type=integer |

## API-0263 GET `/opd/beds`

Function `list_beds` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `ward` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `status_filter` | query | False | False | type=string; enum=active,inactive,all |

## API-0264 POST `/opd/beds`

Function `create_bed` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `bed_number` | body | True | False | type=string |
| `ward_name` | body | True | False | type=string |
| `department_id` | body | False | True | untyped in OpenAPI |
| `bed_type` | body | False | False | type=string; enum=single,double |

## API-0265 POST `/opd/beds/bulk`

Function `create_beds_bulk` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `ward_name` | body | True | False | type=string |
| `prefix` | body | False | False | type=string |
| `start_number` | body | False | False | type=integer |
| `count` | body | False | False | type=integer |
| `pad_width` | body | False | False | type=integer |
| `department_id` | body | False | True | untyped in OpenAPI |
| `bed_type` | body | False | False | type=string; enum=single,double |

## API-0266 DELETE `/opd/beds/by-ward/{ward_name}`

Function `delete_ward` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `ward_name` | path | True | False | type=string |

## API-0267 PATCH `/opd/beds/by-ward/{ward_name}/activate`

Function `activate_ward` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `ward_name` | path | True | False | type=string |

## API-0268 GET `/opd/beds/inventory-summary`

Function `beds_inventory_summary` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0269 DELETE `/opd/beds/{bed_id}`

Function `delete_bed` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `bed_id` | path | True | False | type=integer |

## API-0270 PUT `/opd/beds/{bed_id}`

Function `update_bed` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `bed_id` | path | True | False | type=integer |
| `bed_number` | body | False | True | untyped in OpenAPI |
| `ward_name` | body | False | True | untyped in OpenAPI |
| `department_id` | body | False | True | untyped in OpenAPI |
| `bed_type` | body | False | True | untyped in OpenAPI |

## API-0271 PATCH `/opd/beds/{bed_id}/activate`

Function `activate_bed` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `bed_id` | path | True | False | type=integer |

## API-0272 POST `/opd/bill/generate`

Function `generate_bill` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | body | True | False | type=integer |
| `department_id` | body | True | False | type=integer |
| `doctor_id` | body | True | False | type=integer |
| `registration_fee` | body | False | False | type=number; minimum=0.0 |
| `consultation_fee` | body | False | False | type=number; minimum=0.0 |
| `gst_percent` | body | False | False | type=number; minimum=0.0; maximum=100.0 |
| `extra_items` | body | False | False | type=array |
| `extra_items[].description` | body | True | False | type=string |
| `extra_items[].qty` | body | False | False | type=integer; minimum=1.0 |
| `extra_items[].unit_price` | body | True | False | type=number; minimum=0.0 |
| `extra_items[].reason` | body | False | True | untyped in OpenAPI |
| `pay_later` | body | False | False | type=boolean |
| `payment_mode` | body | False | False | type=string |
| `amount_received` | body | False | True | untyped in OpenAPI |
| `transaction_reference` | body | False | True | untyped in OpenAPI |
| `include_consultation` | body | False | True | untyped in OpenAPI |
| `appointment_id` | body | False | True | untyped in OpenAPI |
| `discount_percent` | body | False | False | type=number; minimum=0.0; maximum=100.0 |

## API-0273 POST `/opd/bill/preview`

Function `preview_bill_fees` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `registration_fee` | body | False | False | type=number; minimum=0.0 |
| `consultation_fee` | body | False | False | type=number; minimum=0.0 |
| `gst_percent` | body | False | False | type=number; minimum=0.0; maximum=100.0 |
| `doctor_id` | body | False | True | untyped in OpenAPI |
| `department_id` | body | False | True | untyped in OpenAPI |

## API-0274 GET `/opd/bills`

Function `list_bills` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `status` | query | False | True | untyped in OpenAPI |
| `search` | query | False | True | untyped in OpenAPI |
| `today_only` | query | False | False | type=boolean |
| `from_date` | query | False | True | untyped in OpenAPI |
| `to_date` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0275 DELETE `/opd/bills/{visit_id}`

Function `delete_bill` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `visit_id` | path | True | False | type=integer |

## API-0276 PUT `/opd/bills/{visit_id}`

Function `update_bill` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `visit_id` | path | True | False | type=integer |
| `department_id` | body | False | True | untyped in OpenAPI |
| `doctor_id` | body | False | True | untyped in OpenAPI |
| `registration_fee` | body | False | True | untyped in OpenAPI |
| `consultation_fee` | body | False | True | untyped in OpenAPI |
| `gst_percent` | body | False | True | untyped in OpenAPI |
| `extra_items` | body | False | True | untyped in OpenAPI |
| `discount_percent` | body | False | True | untyped in OpenAPI |

## API-0277 GET `/opd/dashboard`

Function `dashboard` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0278 GET `/opd/departments`

Function `get_departments` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0279 GET `/opd/doctors/department/{department_id}`

Function `doctors_by_department` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `department_id` | path | True | False | type=integer |

## API-0280 POST `/opd/patient/preview-bill`

Function `preview_bill_register_body` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `department_id` | body | True | False | type=integer |
| `doctor_id` | body | True | False | type=integer |
| `registration_fee` | body | False | False | type=number; minimum=0.0 |
| `consultation_fee` | body | False | False | type=number; minimum=0.0 |
| `gst_percent` | body | False | False | type=number; minimum=0.0; maximum=100.0 |
| `first_name` | body | True | False | type=string; maxLength=100 |
| `phone` | body | True | False | type=string; maxLength=15 |
| `last_name` | body | False | True | untyped in OpenAPI |
| `gender` | body | False | True | untyped in OpenAPI |
| `blood_group` | body | False | True | untyped in OpenAPI |
| `date_of_birth` | body | False | True | untyped in OpenAPI |
| `address` | body | False | True | untyped in OpenAPI |
| `state` | body | False | True | untyped in OpenAPI |
| `aadhaar_number` | body | True | False | type=string; minLength=12; maxLength=12; pattern=^\d{12}$ |
| `email` | body | False | True | untyped in OpenAPI |
| `emergency_contact_name` | body | False | True | untyped in OpenAPI |
| `emergency_contact_phone` | body | False | True | untyped in OpenAPI |
| `allergies` | body | False | True | untyped in OpenAPI |
| `insurance_policy_no` | body | False | True | untyped in OpenAPI |
| `scheduled_at` | body | False | True | untyped in OpenAPI |
| `appointment_id` | body | False | True | untyped in OpenAPI |

## API-0281 POST `/opd/patient/register`

Function `register_and_pay` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `payment_mode` | query | False | False | type=string |
| `pay_later` | query | False | False | type=boolean |
| `amount_received` | query | False | True | untyped in OpenAPI |
| `transaction_reference` | query | False | True | untyped in OpenAPI |
| `department_id` | body | True | False | type=integer |
| `doctor_id` | body | True | False | type=integer |
| `registration_fee` | body | False | False | type=number; minimum=0.0 |
| `consultation_fee` | body | False | False | type=number; minimum=0.0 |
| `gst_percent` | body | False | False | type=number; minimum=0.0; maximum=100.0 |
| `first_name` | body | True | False | type=string; maxLength=100 |
| `phone` | body | True | False | type=string; maxLength=15 |
| `last_name` | body | False | True | untyped in OpenAPI |
| `gender` | body | False | True | untyped in OpenAPI |
| `blood_group` | body | False | True | untyped in OpenAPI |
| `date_of_birth` | body | False | True | untyped in OpenAPI |
| `address` | body | False | True | untyped in OpenAPI |
| `state` | body | False | True | untyped in OpenAPI |
| `aadhaar_number` | body | True | False | type=string; minLength=12; maxLength=12; pattern=^\d{12}$ |
| `email` | body | False | True | untyped in OpenAPI |
| `emergency_contact_name` | body | False | True | untyped in OpenAPI |
| `emergency_contact_phone` | body | False | True | untyped in OpenAPI |
| `allergies` | body | False | True | untyped in OpenAPI |
| `insurance_policy_no` | body | False | True | untyped in OpenAPI |
| `scheduled_at` | body | False | True | untyped in OpenAPI |
| `appointment_id` | body | False | True | untyped in OpenAPI |

## API-0282 GET `/opd/patient/search`

Function `search_patient` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `phone` | query | True | False | type=string |

## API-0283 DELETE `/opd/patient/{patient_id}`

Function `delete_patient` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | path | True | False | type=integer |

## API-0284 GET `/opd/patient/{patient_id}`

Function `get_patient` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | path | True | False | type=integer |

## API-0285 PUT `/opd/patient/{patient_id}`

Function `update_patient` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | path | True | False | type=integer |
| `first_name` | body | False | True | untyped in OpenAPI |
| `phone` | body | False | True | untyped in OpenAPI |
| `last_name` | body | False | True | untyped in OpenAPI |
| `gender` | body | False | True | untyped in OpenAPI |
| `blood_group` | body | False | True | untyped in OpenAPI |
| `date_of_birth` | body | False | True | untyped in OpenAPI |
| `address` | body | False | True | untyped in OpenAPI |
| `state` | body | False | True | untyped in OpenAPI |
| `aadhaar_number` | body | False | True | untyped in OpenAPI |
| `email` | body | False | True | untyped in OpenAPI |
| `emergency_contact_name` | body | False | True | untyped in OpenAPI |
| `emergency_contact_phone` | body | False | True | untyped in OpenAPI |
| `allergies` | body | False | True | untyped in OpenAPI |
| `insurance_policy_no` | body | False | True | untyped in OpenAPI |

## API-0286 GET `/opd/patient/{patient_id}/profile`

Function `patient_profile` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | path | True | False | type=integer |

## API-0287 GET `/opd/patients`

Function `list_patients` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `search` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |
| `for_bill_search` | query | False | False | type=boolean |

## API-0288 GET `/opd/payments/history`

Function `payment_history` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `search` | query | False | True | untyped in OpenAPI |
| `payment_mode` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0289 GET `/opd/queue/today`

Function `today_queue` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0290 GET `/opd/settings`

Function `get_opd_settings` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0291 POST `/opd/visit`

Function `create_visit_for_patient` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `payment_mode` | query | False | False | type=string |
| `pay_later` | query | False | False | type=boolean |
| `amount_received` | query | False | True | untyped in OpenAPI |
| `transaction_reference` | query | False | True | untyped in OpenAPI |
| `department_id` | body | True | False | type=integer |
| `doctor_id` | body | True | False | type=integer |
| `registration_fee` | body | False | False | type=number; minimum=0.0 |
| `consultation_fee` | body | False | False | type=number; minimum=0.0 |
| `gst_percent` | body | False | False | type=number; minimum=0.0; maximum=100.0 |
| `patient_id` | body | True | False | type=integer |
| `appointment_id` | body | False | True | untyped in OpenAPI |
| `scheduled_at` | body | False | True | untyped in OpenAPI |
| `waive_registration_fee` | body | False | False | type=boolean |

## API-0292 GET `/opd/visit/{visit_id}/invoice`

Function `get_invoice` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `visit_id` | path | True | False | type=integer |

## API-0293 POST `/opd/visit/{visit_id}/pay`

Function `collect_payment` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `visit_id` | path | True | False | type=integer |
| `payment_mode` | body | False | False | type=string |
| `paid_amount` | body | True | False | type=number |
| `transaction_reference` | body | False | True | untyped in OpenAPI |

## API-0294 GET `/opd/visits/today`

Function `today_billing_visits` in `Routers.opd`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |


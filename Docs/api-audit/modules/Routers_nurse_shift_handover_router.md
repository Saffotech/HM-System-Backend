# Fields for `Routers.nurse_shift_handover_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0241 GET `/nurse/handover`

Function `get_handovers` in `Routers.nurse_shift_handover_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `handover_uid` | query | False | True | untyped in OpenAPI |
| `patient_id` | query | False | True | untyped in OpenAPI |
| `patient_uid` | query | False | True | untyped in OpenAPI |
| `patient_name` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `ward_name` | query | False | True | untyped in OpenAPI |
| `shift_date` | query | False | True | untyped in OpenAPI |
| `outgoing_nurse_id` | query | False | True | untyped in OpenAPI |
| `outgoing_nurse_name` | query | False | True | untyped in OpenAPI |
| `replacement_nurse_id` | query | False | True | untyped in OpenAPI |
| `taken_over` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |

## API-0242 POST `/nurse/handover`

Function `create_handover` in `Routers.nurse_shift_handover_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `ward_name` | body | True | False | type=string; minLength=2; maxLength=150 |
| `department_id` | body | False | True | untyped in OpenAPI |
| `shift_date` | body | False | True | untyped in OpenAPI |
| `shift_start` | body | False | True | untyped in OpenAPI |
| `shift_end` | body | False | True | untyped in OpenAPI |
| `general_notes` | body | False | True | untyped in OpenAPI |

## API-0243 DELETE `/nurse/handover/patients/{patient_summary_id}`

Function `delete_handover_patient` in `Routers.nurse_shift_handover_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_summary_id` | path | True | False | type=integer; minimum=1 |

## API-0244 GET `/nurse/handover/{handover_id}`

Function `get_handover_detail` in `Routers.nurse_shift_handover_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `handover_id` | path | True | False | type=integer; minimum=1 |

## API-0245 POST `/nurse/handover/{handover_id}/patients/bulk`

Function `add_handover_patients` in `Routers.nurse_shift_handover_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `handover_id` | path | True | False | type=integer; minimum=1 |
| `patients` | body | True | False | type=array; minItems=1 |
| `patients[].patient_id` | body | True | False | type=integer |
| `patients[].patient_summary` | body | False | True | untyped in OpenAPI |
| `patients[].pending_tasks` | body | False | True | untyped in OpenAPI |
| `patients[].critical_alerts` | body | False | True | untyped in OpenAPI |
| `patients[].medication_pending` | body | False | True | untyped in OpenAPI |
| `patients[].doctor_instructions` | body | False | True | untyped in OpenAPI |

## API-0246 PUT `/nurse/handover/{handover_id}/submit`

Function `submit_handover` in `Routers.nurse_shift_handover_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `handover_id` | path | True | False | type=integer; minimum=1 |


# Patient API contract (source audit)

Audit date: 2026-12-16. Source of truth: `HM-System-Backend` as implemented. No OpenAPI-only claims.

**Verification (second audit, 2026-12-16).**

- **Runtime verified** against the installed stack **FastAPI 0.135.3 / Starlette 1.10.0** (`requirements.txt`) using `TestClient` on a throwaway app. No hospital database, email, OTP, or payment was used.
- **Source code verified** for response fields that are built in Python (counts, bill-exists payload, invoice keys, lab report, patient permissions).
- **Not runtime-verified against Postgres.** Tenant isolation was read from `Models/tenant_filter.py` and not executed.

**Global error shape.** `main.py` has no custom exception handlers.

- `HTTPException`: `Content-Type: application/json`, body `{"detail": "<string>"}`. `WWW-Authenticate: Bearer` is set when that handler adds the header.
- Request validation: **422**, `Content-Type: application/json`, body `{"detail": [{"type","loc","msg","input","ctx"?}]}`. **Runtime verified:** `input` is the submitted value, including passwords, OTPs, refresh tokens, and Aadhaar numbers when those fields fail validation.
- Missing `Authorization` on `OAuth2PasswordBearer` (`auto_error=True`): **401** (not 403), `Content-Type: application/json`, body `{"detail":"Not authenticated"}`, header `WWW-Authenticate: Bearer`. Runtime verified. Source: FastAPI 0.135.3 `fastapi/security/oauth2.py` `make_not_authenticated_error` uses `HTTP_401_UNAUTHORIZED`.
- A non-Bearer scheme or an empty bearer token is also **401** `Not authenticated` (same function, after the header is parsed).
- Unhandled exception (including uncaught `ValueError` and database integrity errors): **500**, `Content-Type: text/plain; charset=utf-8`, body exactly `Internal Server Error` with no JSON wrapper. Runtime verified against Starlette 1.10.0 `PlainTextResponse` in `starlette/middleware/errors.py`. The exception text is not returned.
- An explicit `HTTPException(status_code=500, detail="Failed to save file")` is still JSON: `{"detail":"Failed to save file"}`.

**Module middleware** (`main.py` `require_path_module`, lines 250–261) only denies paths in `MODULE_PATH_PREFIXES` (`dependencies.py` lines 12–26). `/auth`, `/public`, and `/patient` are not in that list, so a patient token is not rejected by module middleware on these routes.

**Shared authenticated-patient failures** (every route that depends on `get_current_user`, `dependencies.py` 133–162):

| Scenario | Status | `detail` | Source |
|---|---|---|---|
| No `Authorization` header | 401 | Not authenticated | OAuth2PasswordBearer, FastAPI 0.135.3. Runtime verified |
| Malformed / expired / bad signature access token | 401 | Could not validate credentials | `get_current_user` 138–149 |
| `sub` missing | 401 | Could not validate credentials | 146–147 |
| User id not in database | 401 | Could not validate credentials | 153–154 |
| `is_active` false | 403 | Account is deactivated | 155–159 |
| `tv` claim missing or not an int, or not equal to `users.token_version` | 401 | Could not validate credentials | `require_token_version` 95–104, `_reject_if_token_stale` 107–115 |
| `tenant_id` null and role not a platform role | 403 | This account is not linked to a hospital | `_bind_hospital_session` 118–123 |
| Tenant missing or `is_active` false | 403 | Hospital is inactive | 124–128 |
| Role is not `patient` | 403 | Only a patient can use this | `require_patient_user` `patient_portal_service.py` 157–160 |
| No active `patients` row for this user | 404 | No hospital patient record is linked to this login | `patient_for_user` 163–172 |

Role check uses `roles.name == "patient"`. There is no separate permission string on patient routes. Patient data is scoped by `patients.user_id` (and a one-time UHID username link). Another patient’s id in the path returns **404** with the resource-specific message, not 403.

**`care_status` values** (`resolve_care_status`, `patient_portal_service.py` 37–54), priority order, calculated, never stored:

1. `ipd_admitted` — an `ipd_admissions` row with `status == "admitted"`
2. `opd` — an `opd_visits` row today (IST midnight onward) whose lowercased status is not in `cancelled`, `completed`, `complete`, `discharged`
3. `opd_booked` — an appointment `status == scheduled` with `scheduled_at` from today’s IST midnight onward
4. `discharged` — any admission with `status == "discharged"`
5. `none`

On `POST /auth/login` and `GET /auth/me`, the field is **omitted** when the role is not `patient`. For a patient login with no linked patient row it is `"none"` (`care_status_for_user` 146–154). On `GET /patient/me` and `GET /patient/me/summary` it is always present because those calls require a linked patient.

**Content-Type:** JSON endpoints expect `application/json` unless noted as `multipart/form-data`. File downloads return the stored media type (`application/pdf`, `image/jpeg`, `image/png`, or `application/octet-stream`).

**API count in this document: 40.** `POST /auth/register` is staff-only (`users:create`) and is not a patient API.

---

## 1. POST /public/hospitals wait — GET /public/hospitals

- Method: GET. Auth: none. Role: none.
- Purpose: hospitals for the register screen. `public_hospital_router.py` 13–16. `list_public_hospitals` returns active tenants only.
- Success **200**: `[{"id": 1, "name": "City Hospital", "code": "CITY"}]` (`PublicHospitalOut`).
- Errors: database failure **500**. No query parameters.

## 2. POST /auth/patient/register

- Auth: none. Status **201**. `auth.py` 173–175 → `register_patient_account` `auth_service.py` 26–89.
- Body `PatientSelfRegister` (`schemas.py` 23–42):

| Field | Type | Required | Null | Constraints |
|---|---|---|---|---|
| first_name | string | yes | no | min 1, max 100 |
| last_name | string | no | yes | no max in schema |
| phone | string | yes | no | min 10, max 15 (character length, before digit strip) |
| email | email | yes | no | EmailStr; stored lowercased. `users.email` unique |
| password | string | yes | no | min 8, max 72 |
| date_of_birth | date `YYYY-MM-DD` | yes | no | |
| gender | int | yes | no | ge 1, le 4. Stored label: 1 Male, 2 Female, 3 Other, 4 Prefer not to say (`patient_schema.py` 7–13) |
| aadhaar_number | string | yes | no | exactly 12, regex `^\d{12}$` |
| address, state, allergies, insurance_policy_no, emergency_contact_name, emergency_contact_phone | string | no | yes | no length cap in this schema |
| blood_group | string | no | yes | max 5; **no** allowed-value check on register |
| emergency_contact_relation | string | no | yes | max 50 |
| hospital_code | string | yes | no | min 1, max 50; matched case-insensitively to an **active** tenant |

Service rules after schema: phone digits must be ≥ 10 or **422** `Phone must be at least 10 digits` (line 51). Stored phone is last 15 digits. Duplicate email **409** `Email already registered` (line 36). Unknown or inactive hospital **404** `Hospital not found` (line 47).

Success:

```json
{
  "message": "Patient account created",
  "user_id": 10,
  "patient_id": 4,
  "patient_uid": "UHID-...",
  "email": "patient@example.com",
  "hospital_code": "CITY"
}
```

Aadhaar uniqueness is `patient_service._ensure_aadhaar_unique` (`patient_service.py` 67–80), called from `create_patient_record` (101–103). Because `register_patient_account` sets `db.info["tenant_id"]` first (`auth_service.py` 67), the tenant filter limits the lookup to that hospital. Duplicate Aadhaar in the same hospital:

```json
{"detail": "Patient with this Aadhaar already exists. UID: <existing patient_uid>"}
```

Status **409**. The message includes the other patient’s UHID. There is no unique constraint on `patients.aadhaar_number` (`Models/patient.py` 57). Phone is not checked for uniqueness on this path. `Phone number already in use` (`opd_service.py` 882) belongs to staff `update_patient`, not self-register.

Whitespace-only `first_name` of length ≥ 1 passes Pydantic (`" "`), then `strip()` can store an empty name. **Validation gap.**

## 3. POST /auth/login

- Body: `email` (EmailStr, required), `password` (string, required, no min length). `auth.py` 215–306.
- Success **200** includes tokens from `_issue_token_pair` (128–160) plus `care_status` only for role `patient`:

```json
{
  "access_token": "<jwt>",
  "refresh_token": "<jwt>",
  "token_type": "bearer",
  "role": "patient",
  "permissions": [],
  "first_name": "Ada",
  "user_id": 10,
  "tenant_id": 1,
  "hospital": {"id": 1, "name": "City Hospital", "code": "CITY"},
  "primary_role": "patient",
  "primary_module": null,
  "grants": [],
  "allowed_modules": [],
  "care_status": "none"
}
```

`_module_access_payload` (`auth.py` 47–56) copies only `primary_role`, `primary_module`, `grants`, and `allowed_modules` from `access_payload`. It does **not** copy `department`, `departments`, `department_assignments`, or `active_departments`.

`patient` is not in `MODULE_ROLES` (`module_access_service.py` 21–29), so `module_for_role("patient")` is `None`. `_compute` then returns `primary_module: null`, `grants: []`, `allowed_modules: []`, and `permissions` from `permission_names_for_user`. Seed data gives the patient role an empty permission list (`seed.py` 249–252). A hospital that later assigns permissions to that role will see those names in `permissions`. With the seed, `permissions` is `[]`.

`hospital` is `null` when `user.tenant` is null (login is then blocked for a patient by `_hospital_blocked`).

Failures (`auth.py` 232–276):

- Wrong email or password, or `deleted_at` set: **401** `Invalid email or password`
- Inactive: **403** `Account is deactivated`
- Inactive hospital: **403** `Hospital is inactive`
- No tenant: **403** `This account is not linked to a hospital`

Login increments `token_version`, so older access tokens die. Access JWT lifetime default `ACCESS_TOKEN_EXPIRE_MINUTES = 1200` (`config.py` 14). Refresh lifetime `REFRESH_TOKEN_EXPIRE_DAYS = 7`. Absolute session `SESSION_ABSOLUTE_EXPIRE_MINUTES = 10080` is embedded as `session_exp`.

## 4. POST /auth/logout

- Auth: bearer. Body: none. `auth.py` 309–348.
- Success **200**: `{"message": "Logged out successfully"}`.
- Increments `token_version` only if the token’s `tv` still matches. A stale token already fails in `get_current_user` before this update.
- Same credential errors as the shared table.

## 5. POST /auth/refresh

- Auth: none (token is in the body). `RefreshTokenRequest.refresh_token` required string, no length cap (`schemas.py` 57–58). `auth.py` 351–414.
- Success **200**:

```json
{
  "access_token": "<jwt>",
  "refresh_token": "<jwt>",
  "token_type": "bearer",
  "permissions": []
}
```

`care_status`, `role`, `user_id`, and `hospital` are **not** returned on refresh.

Failures, all **401** `Invalid or expired refresh token` unless noted:

- JWT decode error, missing `sub`, user missing or deleted (361–380)
- `tv` invalid or not equal to `token_version` (386–397), including after password change or logout
- Refresh `jti` is not the current `refresh_nonce`. A previous nonce is accepted only within **10 seconds** of rotation (`_rotate_refresh_nonce` 74–102). Reuse outside that window also increments `token_version` and clears nonces (95–99), killing the session.
- Concurrent rotation that updates 0 rows (117–122)

Other:

- Inactive user: **403** `Account is deactivated` (381–385)
- Inactive hospital / no hospital: **403** as on login (399–405)

## 6. POST /auth/forgot-password

- Body: `email` EmailStr. `auth.py` 178–186. `password_otp_service.request_password_otp`.
- Success **200** always when the handler returns, including unknown email, inactive user, and in-memory/DB send cap (`MAX_SENDS = 3` per 15 minutes): `{"message": "If an account exists for that email, a code is on its way."}`
- OTP is 6 digits, expires in 10 minutes. Email is queued; this audit did not send mail.
- Invalid email: **422** validation array.
- Rate limit does **not** return 429 on this endpoint (the function returns early). **Behavior gap** versus verify.

## 7. POST /auth/forgot-password/verify

- Body: `email` EmailStr, `otp` string min 6 max 6 (`schemas.py` 65–67).
- Success **200**: `{"verification_token": "<urlsafe>"}`. Grant lasts 10 minutes (`GRANT_MINUTES`).
- **400** `The code is invalid or has expired.` for unknown user, non-digit code, missing/expired/used OTP, or wrong code (`password_otp_service.py` 115–143). Five wrong attempts mark the OTP used.
- **429** `Please wait a few minutes before trying again.` when verify attempts exceed `MAX_ATTEMPTS + 3` in the in-memory window (119–120).
- Pydantic rejects OTP length ≠ 6 with **422** before the service runs.

## 8. POST /auth/forgot-password/confirm

- Body: `verification_token` min 20 max 200, `password` and `confirm_password` min 8 max 72.
- Success **200**: `{"message": "Password updated. Sign in with the new password."}` (`auth.py` 202). Increments `token_version`.
- Mismatch: **422** `Passwords do not match.` (161–162).
- Bad, used, or expired grant, or inactive/deleted user: **400** `The code is invalid or has expired.` (174–183).

## 9. POST /auth/change-password

- Auth: bearer (any role, including patient). `ChangePasswordRequest`: `current_password` required string (no min length), `new_password` min 8 max 72.
- Success **200**: `{"message": "Password updated. Sign in again."}` (`auth_service.py` 115). All existing access tokens stop working.
- **401** `Current password is incorrect` (99)
- **422** `New password cannot be your email address.` (102–105)
- **422** `Choose a different password.` when current equals new (106–107)

## 10. GET /auth/me

- Auth: bearer. `auth.py` 417–464.
- Success **200** for a patient (care_status included):

```json
{
  "user_id": 10,
  "email": "patient@example.com",
  "first_name": "Ada",
  "last_name": "Lovelace",
  "role": "patient",
  "role_id": 8,
  "is_active": true,
  "created_at": "2026-01-01 00:00:00",
  "profile_image_url": null,
  "permissions": [],
  "tenant_id": 1,
  "hospital": {"id": 1, "name": "City Hospital", "code": "CITY"},
  "primary_role": "patient",
  "primary_module": null,
  "grants": [],
  "allowed_modules": [],
  "care_status": "opd_booked"
}
```

`created_at` is `str(user.created_at)`, not necessarily ISO. `profile_image_url` may be a path or null. User row missing after auth: **404** `User not found` (441–442). Unlikely.

---

## Patient portal prefix `/patient`

All routes: bearer, role `patient`, linked patient. JSON.

### 11. GET /patient/departments

Success **200** (`list_departments` 203–227). Active departments with `kind == "doctor"`:

```json
{"departments": [{"id": 3, "name": "General Medicine", "code": "GM"}]}
```

`code` may be null (shape check allows `str | None`, line 183).

### 12. GET /patient/departments/{department_id}/doctors

Path `department_id` int. Non-int path: **422** validation array.

Success **200** (`opd_service.list_department_doctors_with_fees` 147–167):

```json
{
  "department": "General Medicine",
  "doctors": [{
    "id": 12,
    "name": "Dr. Chen",
    "department_id": 3,
    "department_name": "General Medicine",
    "consultation_fee": 500.0
  }]
}
```

Unknown department: **404** `Department not found` (`opd_helpers.get_department` 81–84). Empty doctor list is still 200 with `"doctors": []`.

### 13. GET /patient/doctors/{doctor_id}/slots

Query (both required): `department_id` int, `date` string described as `YYYY-MM-DD` (`patient_portal_router.py` 43–44). No regex on `date`.

Success **200** (`doctor_availability` 1201–1251):

```json
{
  "doctor_id": 12,
  "date": "2026-12-20",
  "slots": [{"time": "09:00", "status": "available"}]
}
```

`status` is `available` or `booked`. Past slots are omitted. Non-working weekday returns `"slots": []` (not an error).

Doctor not in department or inactive: **404** `Doctor not found in the selected department` (`opd_helpers.py` 109).

Invalid `date` (`datetime.fromisoformat` at `appointment_service.py` 1205): uncaught `ValueError`. The client receives **500**, `Content-Type: text/plain; charset=utf-8`, body `Internal Server Error`. The invalid date string is not in the body. Runtime verified for the 500 shape; the slot function itself was not executed.

### 14. POST /patient/appointments

Body `PatientBookAppointment` (`patient_portal_schema.py` 9–18):

| Field | Type | Required | Null | Notes |
|---|---|---|---|---|
| doctor_id | int | yes | no | |
| department_id | int | yes | no | |
| scheduled_at | datetime | yes | no | ISO 8601 |
| reason | string | no | yes | max 500 |

Success **201**: `AppointmentOut.model_dump()` (`book` 251–266, schema 267–287):

```json
{
  "id": 44,
  "appointment_uid": "APT-...",
  "patient_id": 4,
  "patient_name": "Ada Lovelace",
  "patient_uid": "UHID-...",
  "doctor_id": 12,
  "doctor_name": "Dr. Chen",
  "department_id": 3,
  "department_name": "General Medicine",
  "scheduled_at": "2026-12-20T09:00:00+05:30",
  "reason": "Fever",
  "notes": null,
  "appointment_type": "opd",
  "status": "scheduled",
  "payment_status": null,
  "bill_id": null,
  "bill_number": null,
  "total_amount": 0.0,
  "paid_amount": 0.0,
  "balance_amount": 0.0
}
```

Business errors in `create_appointment` (`appointment_service.py`):

- **400** `Cannot book a time that has already passed` (852–856)
- **400** `The hospital is closed for this doctor on the selected day.` (837–841)
- **409** `Patient is currently admitted in IPD` (860–864)
- **409** `Patient already has an appointment on this date` (871–875)
- **404** `Doctor not found in the selected department` via resolve path (same helper)

`notes` is not accepted from the patient body (`extra` is not `forbid` on this model, so unknown fields are **ignored** by default Pydantic v2).

### 15. GET /patient/appointments

No query params on the router. Service calls `list_appointments(..., patient_id=..., limit=50)` (`my_appointments` 269–271).

Success **200**. Keys are fixed in `_appointment_list_count_maps` (`appointment_service.py` 658–679):

```json
{
  "counts": {"scheduled": 1, "completed": 0, "cancelled": 0},
  "list_counts": {"all": 1, "scheduled": 1, "pending": 0, "completed": 0, "cancelled": 0},
  "total": 1,
  "page": 1,
  "limit": 50,
  "appointments": []
}
```

`list_counts.scheduled` is `counts.scheduled` minus unpaid scheduled rows (`pending`). `list_counts.all` is the sum of the three status counts. Each appointment matches `AppointmentOut`. Listing may cancel past open appointments before returning (`list_appointments` 955–961). Source verified. Not executed against a database.

### 16. GET /patient/appointments/{appointment_id}/bill

Preview only. Success **200** (`bill_preview` 300–321):

```json
{
  "appointment_id": 44,
  "registration_fee": 200.0,
  "consultation_fee": 500.0,
  "gst_percent": 5.0,
  "gst_amount": 35.0,
  "grand_total": 735.0
}
```

Fees come from hospital pricing. Registration fee is 0 after any non-cancelled OPD visit. Another patient’s appointment: **404** `Appointment not found` (274–284).

### 17. POST /patient/appointments/{appointment_id}/bill

No body. Success **201** when a new visit is created (`create_bill` 354–365):

```json
{
  "message": "Bill created. Pay to confirm the visit.",
  "patient_id": 4,
  "patient_uid": "UHID-...",
  "bill_number": "BILL-...",
  "token_number": "T-...",
  "visit_id": 9,
  "grand_total": 735.0,
  "payment_status": "pending",
  "appointment_id": 44,
  "appointment_uid": "APT-..."
}
```

If a visit already exists, `create_bill` returns `ensure_bill_for_appointment` (`patient_portal_service.py` 328–330), which returns `VisitSuccessResponse` (`opd_service.py` 676–688). FastAPI serializes that model. Status stays **201**.

```json
{
  "message": "Bill already exists for appointment",
  "patient_id": 4,
  "patient_uid": "UHID-1001",
  "bill_number": "OPD-1001",
  "token_number": "T-12",
  "visit_id": 9,
  "grand_total": 735.0,
  "payment_status": "pending",
  "appointment_id": 44,
  "appointment_uid": "APT-44",
  "scheduled_at": "2026-12-20T09:00:00+05:30"
}
```

`scheduled_at` is present on this path and absent on the first-create dict above. The first-create message is `Bill created. Pay to confirm the visit.` Appointment not found: **404** `Appointment not found`.

### 18. POST /patient/appointments/{appointment_id}/pay

Body `PatientPayAppointment` (21–26):

| Field | Type | Required | Null | Default |
|---|---|---|---|---|
| payment_mode | string | no | no | `"cash"` |
| paid_amount | float | yes | no | must be `gt=0` |
| transaction_reference | string | no | yes | none; no max length |

Success **200** (`collect_payment` 1087–1101):

```json
{
  "message": "Payment recorded",
  "bill_number": "BILL-...",
  "patient_id": 4,
  "patient_uid": "UHID-...",
  "amount_paid": 735.0,
  "total_paid": 735.0,
  "balance_due": 0.0,
  "payment_status": "paid",
  "queue_id": 3,
  "queue_number": "T-1",
  "appointment_id": 44
}
```

`queue_id`, `queue_number`, and `appointment_id` are included only when a queue row is created (`if queue`).

Errors:

- No visit yet: **404** `Create the bill before paying` (372–373)
- Appointment not owned: **404** `Appointment not found`
- Mode disabled: **403** `{Label} payment is disabled by Administrator.` (`validate_payment_mode` 322–327). Empty/whitespace mode skips the check (316–319). **Gap.**
- Insurance with no active provider: **403** `Insurance payment requires an active insurance provider.`
- Already paid: **400** `Bill is already fully paid` (`opd_service.py` 1070–1071)
- Amount over balance: **400** `Amount exceeds balance due ({balance})` (1072–1073)

---

## Profile

### 19. GET /patient/me

Success **200** (`get_profile` 68–96). `gender` is the stored label string. Dates are date/datetime objects serialized by FastAPI.

```json
{
  "user_id": 10,
  "patient_id": 4,
  "patient_uid": "UHID-...",
  "first_name": "Ada",
  "last_name": "Lovelace",
  "full_name": "Ada Lovelace",
  "email": "patient@example.com",
  "phone": "9876543210",
  "gender": "Female",
  "date_of_birth": "1990-01-02",
  "age": 36,
  "blood_group": "O+",
  "address": null,
  "state": null,
  "allergies": null,
  "insurance_policy_no": null,
  "emergency_contact": {"name": null, "phone": null, "relation": null},
  "self_registered": true,
  "registered_at": "2026-01-01T00:00:00",
  "hospital": {
    "id": 1, "name": "City Hospital", "code": "CITY",
    "phone": null, "email": null, "address": null, "city": null
  },
  "care_status": "none"
}
```

`age` is null when `date_of_birth` is null. `hospital` is null when `tenant_id` is null (`_hospital` 51–65).

### 20. PATCH /patient/me

Model `PatientProfileUpdate`, `extra = forbid` (`patient_profile_schema.py` 12–40).

| Field | Type | Required | Null | Max | Notes |
|---|---|---|---|---|---|
| phone | string | no | yes in JSON, rejected in service | 20 | cannot clear |
| address | string | no | yes | 500 | null or blank clears |
| state | string | no | yes | 100 | |
| blood_group | string | no | yes | 5 | `A+ A- B+ B- AB+ AB- O+ O-` after strip/upper; blank → null |
| allergies | string | no | yes | 1000 | |
| insurance_policy_no | string | no | yes | 100 | |
| emergency_contact_name | string | no | yes | 120 | |
| emergency_contact_phone | string | no | yes | 20 | blank clears; if set, ≥ 10 digits |
| emergency_contact_relation | string | no | yes | 50 | |

PATCH behavior (`update_profile` 113–133):

- Omitted fields stay unchanged (`exclude_unset`).
- `{}` succeeds and returns the current profile. No write of those columns.
- Explicit `null` is “set”. Phone null → **422** `Phone cannot be empty`. Other text null → cleared.
- `""` or whitespace on phone → **422** `Phone cannot be empty`. On other text fields → cleared.
- Unknown field including `email`, `first_name`, `gender`: **422** validation array (`extra_forbidden`). No fields are saved.
- Invalid blood group: **422** `Value error, Blood group must be one of: A+, A-, AB+, AB-, B+, B-, O+, O-` (validator message is prefixed by Pydantic’s `Value error`).
- Phone with fewer than 10 digits: **422** `Phone must be at least 10 digits` (service string `detail`, not the validation array).
- Type error on one field rejects the whole request. No partial commit.
- Success **200**: same body as GET `/patient/me`.

### 21. GET /patient/me/summary

Success **200** (`get_summary` 151–160):

```json
{
  "opd_visits": 0,
  "latest_visit": null,
  "ipd_admissions": 0,
  "currently_admitted": false,
  "receipts": 0,
  "outstanding_balance": 0.0,
  "upcoming_appointments": 0,
  "care_status": "none"
}
```

`latest_visit` is the first OPD history item or null. `opd_visits` counts **completed** appointments only (see history). `ipd_admissions` counts **discharged** rows only; `currently_admitted` is separate.

### 22. GET /patient/history/opd

Completed appointments only. Success **200** (`opd_history` 52):

```json
{
  "total": 1,
  "visits": [{
    "appointment_id": 1,
    "appointment_uid": "APT-1",
    "scheduled_at": "2026-12-01T09:00:00+05:30",
    "doctor_name": "Dr. Chen",
    "department_name": "General Medicine",
    "reason": "Fever",
    "token_number": "T-1",
    "bill_number": "BILL-1",
    "payment_status": "paid",
    "total_amount": 735.0
  }]
}
```

Nullable: `reason`, `token_number`, `bill_number`, `payment_status` when no visit.

### 23. GET /patient/history/ipd

Success **200** (`ipd_history` 95–99). `admissions` is discharged only. `current_admission` is the admitted row or null. `total` is the discharged count.

```json
{
  "total": 0,
  "current_admission": null,
  "admissions": [{
    "admission_id": 1,
    "admission_no": "IPD-1",
    "status": "discharged",
    "admitted_at": "2026-11-01T10:00:00",
    "discharged_at": "2026-11-05T11:00:00",
    "ward_name": "Ward A",
    "bed_number": "12",
    "doctor_name": "Dr. Chen",
    "department_name": "General Medicine",
    "payment_type": "cash"
  }]
}
```

---

## Billing prefix `/patient/billing`

### 24. GET /patient/billing/summary

```json
{"outstanding_balance": 100.0, "pending_bills": []}
```

`pending_bills` items match the bill object below where `balance_due > 0.01`.

### 25. GET /patient/billing/bills

```json
{
  "total": 1,
  "bills": [{
    "kind": "opd",
    "id": 9,
    "bill_number": "BILL-1",
    "description": "OPD · General Medicine",
    "bill_date": "2026-12-16T09:00:00",
    "grand_total": 735.0,
    "paid_amount": 0.0,
    "balance_due": 735.0,
    "payment_status": "pending",
    "appointment_id": 44,
    "can_pay": true
  }]
}
```

IPD rows use `kind: "ipd"`, `appointment_id: null`, `can_pay: false`, description `IPD stay · {admission_no}`. Cancelled OPD visits and non-final IPD bills are excluded (`patient_billing_service.py` 65–80).

### 26. GET /patient/billing/payments

```json
{
  "total": 1,
  "payments": [{
    "kind": "opd",
    "receipt_id": 1,
    "bill_id": 9,
    "bill_number": "BILL-1",
    "amount": 735.0,
    "payment_mode": "cash",
    "transaction_reference": null,
    "paid_at": "2026-12-16T10:00:00"
  }]
}
```

### 27. GET /patient/billing/insurance-claims

```json
{
  "total": 1,
  "claims": [{
    "claim_id": 1,
    "admission_id": 2,
    "admission_no": "IPD-2",
    "claim_type": "cashless",
    "insurer": "Insurer",
    "policy_no": "POL1",
    "claimed_amount": 10000.0,
    "approved_amount": 0.0,
    "claim_status": "pending",
    "policy_status": "active",
    "created_at": "2026-12-01T00:00:00"
  }]
}
```

`claim_status` is the column value. Writers in `ipd_insurance_service.py` set `pending`, `approved`, or `rejected`. The column is an unconstrained string. `claim_type` and `policy_status` are returned as stored. No live rows were read.

There is no patient endpoint to create or update a claim.

### 28. GET /patient/billing/opd/{visit_id}/invoice

JSON, not a file. Success **200** from `opd_service.build_invoice` (936–964). `hospital` is `letterhead_for_tenant` (`hospital_settings_service.py` 137–148). Missing settings: **404** `Hospital settings not found` before the invoice is returned.

```json
{
  "hospital": {
    "name": "City Hospital",
    "address_line1": "1 Main Road",
    "address_line2": null,
    "city": "Pune",
    "state": "MH",
    "pincode": "411001",
    "phone": "0200000000",
    "email": "desk@city.example",
    "gstin": "",
    "address": "1 Main Road, Pune, MH, 411001"
  },
  "bill_number": "OPD-1001",
  "token_number": "T-12",
  "visit_date": "16 Dec 2026",
  "patient": {
    "name": "Ada Lovelace",
    "patient_id": 4,
    "patient_uid": "UHID-1001",
    "phone": "9876543210",
    "address": null
  },
  "service": {"department": "General Medicine", "doctor": "Dr. Chen"},
  "bill_items": [
    {"description": "Registration Fee", "qty": 1, "unit_price": 200.0, "amount": 200.0},
    {"description": "Consultation", "qty": 1, "unit_price": 500.0, "amount": 500.0}
  ],
  "payment_history": [
    {"date": "16 Dec 2026", "mode": "cash", "ref": "—", "amount": 700.0}
  ],
  "summary": {
    "subtotal": 700.0,
    "gst_label": "Tax (5% GST)",
    "gst_amount": 35.0,
    "grand_total": 735.0,
    "amount_paid": 700.0,
    "balance_due": 35.0,
    "payment_mode": "cash",
    "payment_status": "partial"
  }
}
```

`gstin` is `""` when the column is null. `address` joins non-empty address parts with `", "`. Empty `visit_date` is `""` when `visit.visit_date` is null. If there are no bill-item rows, the two default lines above are used. `payment_history` is `[]` when nothing was paid. Not owned, cancelled, or missing: **404** `{"detail":"Bill not found"}`.

### 29. GET /patient/billing/ipd/{bill_id}/invoice

JSON. Final bills for this patient only. Success **200** (`ipd_service.build_invoice` 2011–2060). Same `hospital` object as the OPD invoice. Extra fields: `bill_id`, `admission_id`, `admission_no`. `service` adds `ward`, `bed`, and `admission_no`. `summary` has the same keys as the OPD summary. `bill_items[].unit_price` and `amount` are `float(...)`. Missing settings: **404** `Hospital settings not found`.

Missing or not final or not this patient: **404** `Bill not found` (patient service 221). If the bill passes that filter and `build_invoice` cannot see it: **404** `IPD bill not found` (1984–1985).

### 30. POST /patient/billing/opd/{visit_id}/pay

Same body as appointment pay (`PatientPayVisit` subclasses it). Same `collect_payment` success and payment errors. Missing bill: **404** `Bill not found`.

---

## Reports prefix `/patient/reports`

### 31. GET /patient/reports/summary

```json
{"lab_reports": 0, "my_uploads": 0, "prescriptions": 0}
```

`prescriptions` is hard-coded 0 (`reports_summary` 86–90).

### 32. GET /patient/reports/lab

```json
{
  "total": 1,
  "reports": [{
    "report_id": 5,
    "order_id": 8,
    "test_name": "CBC",
    "category": "Hematology",
    "file_name": "cbc.pdf",
    "file_type": "application/pdf",
    "has_file": true,
    "uploaded_at": "2026-12-10T08:00:00"
  }]
}
```

### 33. GET /patient/reports/lab/{report_id}

Success **200** (`get_lab_report` 146–172):

```json
{
  "report_id": 5,
  "order_id": 8,
  "test_name": "CBC",
  "category": "Hematology",
  "priority": "routine",
  "order_status": "completed",
  "sample_collected_at": null,
  "test_performed_at": null,
  "remarks": null,
  "file_name": "cbc.pdf",
  "file_type": "application/pdf",
  "file_size": 12000,
  "has_file": true,
  "uploaded_by_name": "Lab Tech",
  "uploaded_at": "2026-12-10T08:00:00",
  "parameters": [{
    "id": 1,
    "parameter_name": "Hemoglobin",
    "value": "13.2",
    "unit": "g/dL",
    "normal_range": "12-16",
    "flag": null
  }]
}
```

`order_status` and `flag` are enum `.value` or null. `uploaded_by_name` is null when the joined user has no name. Source verified.

Not this patient: **404** `Lab report not found`.

### 34. GET /patient/reports/lab/{report_id}/file

Success **200** file bytes (`FileResponse`), `Content-Disposition` filename from the stored name. Errors: **404** `Lab report not found`, `No file uploaded`, or `File not found` (190–196).

### 35. GET /patient/reports/uploads

```json
{
  "total": 1,
  "reports": [{
    "id": 1,
    "title": "Discharge summary",
    "notes": null,
    "file_name": "note.pdf",
    "file_type": "application/pdf",
    "file_size": 1200,
    "uploaded_at": "2026-12-16T12:00:00"
  }]
}
```

### 36. POST /patient/reports/uploads

`multipart/form-data`. Fields: `title` required form string, `notes` optional, `file` required file (`patient_reports_router.py` 63–77).

Service (`upload_my_report` 246–314):

- Blank title: **422** `Title is required`
- Missing filename: **400** `Uploaded file must include a filename`
- Extension not `.pdf` `.jpg` `.jpeg` `.png`: **400** `Only PDF, JPG, JPEG and PNG files are allowed`
- Empty: **400** `Uploaded file is empty`
- Over 10 MB: **400** `File size exceeds 10 MB`
- Disk `OSError`: **500** `Failed to save file`
- Title stored truncated to 200 characters with **no** error. **Gap.**
- DB failure after save: file deleted, exception re-raised → **500** default. **Requires verification** of the exact body.

Success **201**:

```json
{
  "message": "Report uploaded",
  "id": 1,
  "title": "Discharge summary",
  "notes": null,
  "file_name": "note.pdf",
  "file_type": "application/pdf",
  "file_size": 1200,
  "uploaded_at": "2026-12-16T12:00:00"
}
```

Missing form field: **422** validation array (`loc` includes `body` / field name).

### 37–39. Upload get, file, delete

- GET `/uploads/{report_id}` **200**: `_upload_out` object. **404** `Upload not found`.
- GET `/uploads/{report_id}/file` **200** bytes. **404** `Upload not found` or `File not found`.
- DELETE **200**: `{"message": "Upload deleted", "id": 1}`. **404** `Upload not found`. File unlink failure is logged and still returns 200 (`delete_my_upload` 361–369).

### 40. GET /patient/reports/prescriptions

Success **200** always, after the patient check:

```json
{
  "total": 0,
  "prescriptions": [],
  "message": "Prescriptions will be available in a later release"
}
```

No prescription records are read (`list_prescriptions` 372–378).

---

## Coverage matrix

| Endpoint | Scenarios traced | Verified | Unverified | Gaps |
|---|---|---|---|---|
| GET /public/hospitals | 200, 500 | source | inactive hospital filter SQL not re-read | none material |
| POST /auth/patient/register | 201, 409, 404, 422 schema, 422 phone | source | aadhaar/phone 409 wording inside `create_patient_record`; race on unique email | whitespace first_name; blood group not checked |
| POST /auth/login | 200, 401, 403 | source + tests exist for session | exact `permissions` for patient role | |
| POST /auth/logout | 200, auth failures | source | | |
| POST /auth/refresh | 200, 401 reuse, 403 | source | 10s overlap not executed | refresh omits care_status |
| POST /auth/forgot-password | 200 even if unknown | source | email dispatch | silent rate limit |
| POST /auth/forgot-password/verify | 200, 400, 429, 422 | source | | |
| POST /auth/forgot-password/confirm | 200, 400, 422 | source | | |
| POST /auth/change-password | 200, 401, 422 | source; tests exist | | |
| GET /auth/me | 200, 404 | source | profile_image_url format | |
| GET /patient/departments | 200, patient 403/404 | source | redis cache miss shape | |
| GET .../doctors | 200, 404 dept | source | | |
| GET .../slots | 200, 404 doctor | source | bad date → 500 not executed | no date format check |
| POST /patient/appointments | 201, 400, 409, 404, 422 | source | | unknown JSON fields ignored |
| GET /patient/appointments | 200 | source | `counts` keys | limit hard-coded 50, no paging params |
| GET/POST bill, POST pay | 200/201, 400, 403, 404 | source | `ensure_bill_for_appointment` body | empty payment_mode skips mode check |
| GET/PATCH /patient/me | 200, 422 | source | | |
| GET summary, histories | 200 | source | | |
| Billing list/summary/pay/invoices | 200, 400, 403, 404 | source | letterhead object keys | invoices are JSON |
| Reports lab/upload/file/delete | 200/201, 400, 404, 422, 500 | source | DB exception body after upload | title silently truncated; prescriptions stub |
| GET prescriptions | 200 empty | source | | feature not built |

**Not 100% coverage of a live database.** FastAPI 401/422/500 shapes were runtime-verified. Appointment counts, bill-exists JSON, letterhead keys, lab-report keys, and patient permission resolution were source-verified and are no longer open. Still not executed: Postgres tenant filter, refresh reuse window, and payment recording.

## Payments have no gateway check

`POST /patient/appointments/{id}/pay` and `POST /patient/billing/opd/{visit_id}/pay` call `opd_service.collect_payment` (`patient_portal_service.py` 375–384, `patient_billing_service.py` 230–239). That function writes a `PaymentTransaction`, updates `paid_amount` / `payment_status`, commits, and may enqueue the patient (`opd_service.py` 1068–1084). It does not call a payment provider, and it does not require a staff user. Any enabled `payment_mode` (`cash`, `upi`, `card`, `insurance`, or whatever the hospital enabled) is accepted from the patient token. `transaction_reference` is stored as sent. This is how the code works today. It is a security risk if those routes are exposed to the mobile app before a gateway or staff confirmation exists. IPD patient pay does not exist.

## Request and error examples

Representative bodies. Dates and ids are synthetic. Error `detail` strings are the backend strings. Validation `msg` text below matches FastAPI 0.135.3 / Pydantic output from the probe.

### GET /public/hospitals

Request: no body. Error example (database failure): `500` `text/plain` body `Internal Server Error`.

### POST /auth/patient/register

```json
{
  "first_name": "Ada",
  "last_name": "Lovelace",
  "phone": "9876543210",
  "email": "ada@example.com",
  "password": "correct-horse",
  "date_of_birth": "1990-01-02",
  "gender": 2,
  "aadhaar_number": "123412341234",
  "address": "1 Main Road",
  "state": "MH",
  "blood_group": "O+",
  "allergies": null,
  "insurance_policy_no": null,
  "emergency_contact_name": "Charles",
  "emergency_contact_phone": "9876500000",
  "emergency_contact_relation": "Spouse",
  "hospital_code": "CITY"
}
```

Duplicate email: `409` `{"detail":"Email already registered"}`.

Short password (runtime-verified shape; `input` echoes the password):

```json
{"detail":[{"type":"string_too_short","loc":["body","password"],"msg":"String should have at least 8 characters","input":"short","ctx":{"min_length":8}}]}
```

### POST /auth/login

```json
{"email":"ada@example.com","password":"correct-horse"}
```

`401` `{"detail":"Invalid email or password"}`.

### POST /auth/logout

No body. Header `Authorization: Bearer <access>`. Missing header: `401` `{"detail":"Not authenticated"}`.

### POST /auth/refresh

```json
{"refresh_token":"<refresh jwt>"}
```

`401` `{"detail":"Invalid or expired refresh token"}`.

`refresh_token` is a required string with no minimum length. `""` is accepted by Pydantic and then fails JWT decode as that 401. A missing field is 422:

```json
{"detail":[{"type":"missing","loc":["body","refresh_token"],"msg":"Field required","input":{}}]}
```

The `input` on that 422 is the request object. A wrong type such as `"refresh_token": 1` echoes `1` in `input`. The token string itself is echoed only when a constraint on that field fails. This field has no length constraint, so a bad JWT is not echoed; it becomes the 401 string.

### POST /auth/forgot-password

```json
{"email":"ada@example.com"}
```

Unknown email is still `200` `{"message":"If an account exists for that email, a code is on its way."}`. Bad email is 422 and `input` is the submitted string.

### POST /auth/forgot-password/verify

```json
{"email":"ada@example.com","otp":"123456"}
```

`400` `{"detail":"The code is invalid or has expired."}`. OTP `"12"` is 422 and `input` is `"12"`.

### POST /auth/forgot-password/confirm

```json
{"verification_token":"abcdefghijklmnopqrst","password":"new-password","confirm_password":"new-password"}
```

`422` `{"detail":"Passwords do not match."}` when the two passwords differ. That one is a string `detail`, not an array, so the passwords are not echoed. A too-short `verification_token` is a 422 array and **does** echo `input`.

### POST /auth/change-password

```json
{"current_password":"correct-horse","new_password":"new-password-1"}
```

`401` `{"detail":"Current password is incorrect"}`.

### GET /auth/me

No body. `401` `{"detail":"Could not validate credentials"}` for a bad bearer token.

### GET /patient/departments

No body. Non-patient: `403` `{"detail":"Only a patient can use this"}`.

### GET /patient/departments/3/doctors

No body. Unknown id: `404` `{"detail":"Department not found"}`. Path `abc`: 422 array, `loc` `["path","department_id"]`.

### GET /patient/doctors/12/slots?department_id=3&date=2026-12-20

No body. Missing query: 422 `loc` `["query","date"]` or `department_id`. Doctor mismatch: `404` `{"detail":"Doctor not found in the selected department"}`.

### POST /patient/appointments

```json
{"doctor_id":12,"department_id":3,"scheduled_at":"2026-12-20T09:00:00+05:30","reason":"Fever"}
```

`400` `{"detail":"Cannot book a time that has already passed"}`. `409` `{"detail":"Patient already has an appointment on this date"}`.

### GET /patient/appointments

No body. Counts object is documented above.

### GET /patient/appointments/44/bill

No body. `404` `{"detail":"Appointment not found"}`.

### POST /patient/appointments/44/bill

No body. First create and already-exists bodies are documented above.

### POST /patient/appointments/44/pay

```json
{"payment_mode":"upi","paid_amount":735.0,"transaction_reference":"UPI123"}
```

`404` `{"detail":"Create the bill before paying"}`. `400` `{"detail":"Bill is already fully paid"}`. `403` `{"detail":"UPI payment is disabled by Administrator."}`.

### GET /patient/me, GET /patient/me/summary, GET /patient/history/opd, GET /patient/history/ipd

No body. No linked patient: `404` `{"detail":"No hospital patient record is linked to this login"}`.

### PATCH /patient/me

```json
{"phone":"9876543210","address":"2 Side Street","blood_group":"A+","allergies":null}
```

Unknown field:

```json
{"detail":[{"type":"extra_forbidden","loc":["body","email"],"msg":"Extra inputs are not permitted","input":"ada@example.com"}]}
```

Empty phone: `422` `{"detail":"Phone cannot be empty"}` (string, not an array).

### GET /patient/billing/summary, /bills, /payments, /insurance-claims

No body. Same patient-link 404 as profile.

### GET /patient/billing/opd/9/invoice and GET /patient/billing/ipd/3/invoice

No body. `404` `{"detail":"Bill not found"}`.

### POST /patient/billing/opd/9/pay

Same JSON as appointment pay. `404` `{"detail":"Bill not found"}`. `400` `{"detail":"Amount exceeds balance due (35.0)"}` when `paid_amount` is above the balance. The number in the message is `visit.balance_due` interpolated, so the exact text depends on the stored value.

### GET /patient/reports/summary, /lab, /prescriptions

No body. Prescriptions success is the empty stub documented above.

### GET /patient/reports/lab/5 and GET /patient/reports/lab/5/file

No body. `404` `{"detail":"Lab report not found"}`. File with no upload: `404` `{"detail":"No file uploaded"}`.

### GET /patient/reports/uploads, GET /patient/reports/uploads/1, GET file, DELETE

No body. `404` `{"detail":"Upload not found"}`.

### POST /patient/reports/uploads

`multipart/form-data`: `title=Discharge summary`, `notes=From another hospital`, `file` = a `.pdf` under 10 MB. Not JSON.

`422` `{"detail":"Title is required"}` when the title is blank. `400` `{"detail":"Only PDF, JPG, JPEG and PNG files are allowed"}`. `400` `{"detail":"File size exceeds 10 MB"}`. Missing `file` part: 422 array, `loc` includes `body` and `file`.

## Coverage after this pass

| Check | Result |
|---|---|
| Missing token | Runtime verified: 401 JSON `Not authenticated` |
| Unhandled 500 | Runtime verified: `text/plain` `Internal Server Error` |
| 422 echoes secrets | Runtime verified |
| Appointment counts | Source verified |
| Existing bill JSON | Source verified |
| Invoice and letterhead | Source verified |
| Lab report detail | Source verified |
| Patient permissions | Source verified from seed plus `_compute` |
| Tenant filter behavior | Source verified, not executed |
| Payment without gateway | Source verified. No payment was sent |

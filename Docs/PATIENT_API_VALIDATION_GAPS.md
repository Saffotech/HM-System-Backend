# Patient API validation gaps

Second audit. No backend code was changed. Classifications:

- **Confirmed bug:** behavior that contradicts the API’s own contract or returns the wrong protocol response.
- **Security risk:** a caller with a patient token, or a validation failure, can do or learn something the hospital did not intend.
- **Intentional rule:** coded on purpose (empty prescriptions, IPD not payable in the app, generic forgot-password message).
- **Feature gap:** the mobile brief asked for something the backend does not implement.
- **Optional improvement:** inconsistency that is safe to leave until a planned change.

Runtime checks used FastAPI **0.135.3** and Starlette **1.10.0** with `TestClient`. No production data, payment, or email.

## Missing validation

1. **Register `first_name`.** `min_length=1` allows `" "`. `register_patient_account` stores `strip()`, which can be empty (`auth_service.py` 54). No 422.
2. **Register `last_name`, `address`, `state`, `allergies`, `insurance_policy_no`, `emergency_contact_name`, `emergency_contact_phone`.** No max length on `PatientSelfRegister` (`schemas.py` 27–40). Profile PATCH limits the same concepts. Register and profile disagree.
3. **Register `blood_group`.** Max length 5 only. Allowed values are enforced only on PATCH (`patient_profile_schema.py` 32–39).
4. **Register phone.** Schema checks string length 10–15, then the service strips non-digits. `"+91 98765 43210"` is 16 characters and fails the schema before the digit check. A 10-character string of letters fails later with `Phone must be at least 10 digits`. Two different 422 shapes.
5. **Login `password`.** No minimum length (`schemas.py` 45–47).
6. **`ChangePasswordRequest.current_password`.** No length rule.
7. **Slot `date` query.** Documented as `YYYY-MM-DD` but parsed with `datetime.fromisoformat` (`appointment_service.py` 1205). Invalid values are not turned into 422. They surface as an unhandled `ValueError` (500).
8. **`payment_mode`.** Default `"cash"`. `validate_payment_mode` returns immediately when the stripped value is empty (`opd_settings_service.py` 316–319), so `" "` is not rejected and is not checked against enabled modes.
9. **`transaction_reference`.** No max length.
10. **`PatientBookAppointment`.** `extra` is not `forbid`. Unknown JSON keys are dropped. PATCH profile rejects unknown keys. Inconsistent.
11. **Upload `title`.** Blank is 422, but a title longer than 200 characters is stored as `clean_title[:200]` with no error (`patient_reports_service.py` 291).
12. **Upload content type.** Only the filename extension is checked. A `.pdf` name with a non-PDF body is accepted.
13. **Forgot-password send rate limit.** Over the cap, `request_password_otp` returns without error (`password_otp_service.py` 87–93) and the router still returns 200. Verify uses 429 for a different counter.
14. **Forgot-password confirm.** No check that the new password differs from the current password or is not the email. Change-password has both checks.
15. **Gender on the profile response** is a string label. Register accepts an int 1–4. The app must not send the label back; profile PATCH does not accept gender at all.
16. **No patient prescription API.** `GET /patient/reports/prescriptions` always returns an empty list and a placeholder message.
17. **Invoices are JSON**, not file downloads. There is no patient PDF endpoint. Lab and upload files are the only binary downloads.
18. **Appointment list** has no query parameters. Page size is fixed at 50 (`my_appointments`). Older rows are omitted with no `next` flag beyond `total`.
19. **`GET /patient/appointments` response** includes `counts` and `list_counts` built for the staff list. Keys were not fully enumerated in this audit (see main doc).
20. **Email uniqueness race.** Application checks then inserts. A concurrent duplicate hits `users.email` unique and is not mapped to 409. It becomes 500 unless a handler exists (none in `main.py`).
21. **Database errors** are not normalized. Upload commit failure re-raises (`patient_reports_service.py` 302–309).

## Classification

### Confirmed bugs

1. **Invalid slot `date` becomes a plain-text 500** instead of 422 (`appointment_service.py` 1205). Runtime verified that unhandled errors are `text/plain` `Internal Server Error`.
2. **Second call to create a bill still returns HTTP 201** with a different JSON shape (`scheduled_at` added, message `Bill already exists for appointment`). Clients that only handle the first-create body will miss `scheduled_at` and misread the message.
3. **Earlier documentation said a missing token is 403.** FastAPI 0.135.3 returns **401** `{"detail":"Not authenticated"}`. The corrected contract is in the main document. This was a documentation bug, not an application bug.
4. **Earlier documentation said unhandled 500s are JSON.** They are plain text. Explicit `HTTPException(500)` remains JSON (`Failed to save file`).

### Security risks

1. **Patient pay records money with no gateway and no staff user.** Both pay routes call `collect_payment`, which inserts a payment and can move the visit to `paid`. `transaction_reference` is not checked. Confirmed by reading `opd_service.py` 1068–1084. No payment was sent.
2. **422 responses echo secrets.** Runtime verified on FastAPI 0.135.3: `input` contains the submitted password, OTP, refresh token, email, and (when that field fails) Aadhaar number. A log or a proxy that stores 422 bodies stores those values.
3. **Duplicate Aadhaar returns another patient’s UHID** in `detail` (`patient_service.py` 79). Same-hospital disclosure.
4. **Empty `payment_mode` skips the enabled-mode check** (`validate_payment_mode` 316–319). `"   "` is not rejected.
5. **Upload trust is the file extension only.** Content is not sniffed.

### Intentional business rules

1. Forgot-password always returns the same 200 message when the handler finishes, including an unknown email.
2. Refresh reuse outside 10 seconds invalidates the session.
3. IPD `can_pay` is false. There is no patient IPD pay route.
4. Prescriptions return an empty list and a fixed message.
5. Invoices are JSON for the app to render, not PDF bytes.
6. Other patients’ ids return 404, not 403.
7. Login failure for a deleted user uses the same 401 as a wrong password.
8. Patient role is not a module. Seed permissions are empty, so `permissions` is `[]` unless a hospital assigns some.

### Feature gaps

1. No prescription records.
2. No patient claim create or update.
3. No change of hospital after registration.
4. Appointment list is capped at 50 with no page query.
5. Register and profile field limits do not match (see the numbered list below).

### Optional improvements

1. One error shape for 422 string `detail` and 422 arrays.
2. `WWW-Authenticate` on refresh 401, matching access-token 401.
3. Reject unknown fields on `PatientBookAppointment` the way PATCH profile does.
4. Map unique-email races to 409 instead of a plain-text 500.
5. Do not silently truncate upload titles at 200 characters.
6. Apply the change-password email and reuse checks to forgot-password confirm.

## Missing validation

| Case | Codes in use |
|---|---|
| Not authenticated | 401 `Not authenticated` (missing header, FastAPI 0.135.3) vs 401 `Could not validate credentials` (bad bearer) vs 401 `Invalid or expired refresh token` (refresh) vs 401 `Invalid token` inside `PermissionChecker` (patient routes do not use that class) |
| Not found vs forbidden for other patients’ ids | Always 404, never 403, so clients cannot distinguish “missing” from “not yours” |
| Business rule failures | 400 (slot, payment amount), 403 (payment mode disabled), 409 (duplicate email, duplicate day, IPD admitted), 422 (phone, password rules, Pydantic) |
| Second bill create | Route status stays **201** even when `ensure_bill_for_appointment` returns an existing bill (`patient_portal_service.py` 328–330) |
| Delete upload when the disk file is already gone | Still **200** (`delete_my_upload` 361–369) |
| Forgot-password abuse | Send path **200**; verify path **429** |

## Inconsistent error body shapes

1. Most service errors: `{"detail": "<string>"}`.
2. Pydantic errors: `{"detail": [ {type, loc, msg, input} ]}`.
3. Success and some failures use `message` at the top level (`Password updated...`) while errors use `detail`. Clients must branch on HTTP status before reading `detail`.
4. Custom blood-group text is wrapped by Pydantic (`Value error, ...`) inside the array. Phone errors from the service are a plain string `detail` at 422. Same status, two shapes.
5. 401 responses from `get_current_user` include header `WWW-Authenticate: Bearer`. Refresh 401 responses do not set that header (`auth.py` 357–364).
6. Login does not return `care_status` for non-patients (field omitted). Refresh never returns `care_status` even for patients.

## Undocumented by OpenAPI relative to code

Routes return raw dicts with no `response_model`, except `GET /public/hospitals` (`response_model=list[PublicHospitalOut]`). Swagger will show 200/201 and the request models, and will not list the 400/403/404/409 strings above. File routes are `FileResponse`, not JSON.

`POST /auth/register` appears beside patient register in the auth tag. It requires `users:create` and is not a patient API.

## Feature gaps versus the mobile brief

- Prescriptions: stub only.
- Insurance claims: read-only list. No submit or appeal endpoint on the patient router.
- IPD bills: `can_pay` is always false. No patient IPD pay route.
- Hospital selection after registration: no patient endpoint to change `tenant_id`. Selection is `hospital_code` at register and `GET /public/hospitals` before that.

## Verification status

| Class | Meaning in this audit |
|---|---|
| Source code verified | Branch, status, and message string were read in the cited file |
| Existing test verified | Tests exist for care status, change password, and session deadline; not re-run in this audit |
| Runtime verified | FastAPI 0.135.3 TestClient: missing token 401 JSON; unhandled 500 `text/plain` `Internal Server Error`; 422 `input` echoes password, OTP, and token. No Postgres, email, OTP send, or payment |
| Requires verification | `counts` object keys, `ensure_bill_for_appointment` JSON, letterhead keys, patient `permissions` array, exact 500 body, aadhaar duplicate message path |

Do not treat this report as 100% branch coverage. Nested payment, queue, and email side effects inside `collect_payment` and `create_appointment` can raise additional `HTTPException`s from helpers that were not all opened line by line (department doctor resolution and payment mode were opened; queue notification failures were not).

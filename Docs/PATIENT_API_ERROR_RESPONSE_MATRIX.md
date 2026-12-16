# Patient API error response matrix

Format received by the app. String `detail` unless the row says validation array.

Validation array (status **422**):

```json
{"detail": [{"type": "missing", "loc": ["body", "email"], "msg": "Field required", "input": {}}]}
```

`msg` and `type` are Pydantic’s. Do not match them as exact product copy beyond the custom messages listed below.

Shared auth rows apply to every bearer route. Mobile handling is a recommendation, not backend behavior.

| API | Scenario | Status | Exact `detail` or body | Mobile handling | Source |
|---|---|---|---|---|---|
| All bearer `/patient/*`, `/auth/logout`, `/auth/change-password`, `/auth/me` | No Authorization | 401 | Not authenticated | Open login. Header `WWW-Authenticate: Bearer`. `Content-Type: application/json` | FastAPI 0.135.3 `OAuth2PasswordBearer`. Runtime verified |
| Same | Bad, expired, or stale access token (`tv`) | 401 | Could not validate credentials | Refresh once, then login | `dependencies.py` 138–115 |
| Same | Inactive user | 403 | Account is deactivated | Block the app | 155–159 |
| Same | Inactive hospital | 403 | Hospital is inactive | Show hospital message | 124–128 |
| Same | No hospital on account | 403 | This account is not linked to a hospital | Contact hospital | 118–123 |
| All `/patient/*` that call `patient_for_user` | Non-patient role | 403 | Only a patient can use this | Do not call these APIs | `patient_portal_service.py` 160 |
| Same | No linked patient | 404 | No hospital patient record is linked to this login | Support screen | 168–171 |
| Any JSON body | Missing required field, wrong type, extra field on PATCH | 422 | validation array | Show `msg` for `loc` | FastAPI default |
| Any | Unhandled exception | 500 | Body is the plain text `Internal Server Error`. Not JSON. `Content-Type: text/plain; charset=utf-8` | Generic retry. Do not parse JSON | Starlette 1.10.0. Runtime verified |
| GET /public/hospitals | DB down | 500 | plain text `Internal Server Error` | Retry | no handler. Runtime verified shape |
| POST /auth/patient/register | Duplicate email | 409 | Email already registered | Ask to sign in | `auth_service.py` 36 |
| POST /auth/patient/register | Bad or inactive hospital code | 404 | Hospital not found | Reload hospital list | 47 |
| POST /auth/patient/register | Fewer than 10 digits after strip | 422 | Phone must be at least 10 digits | Fix phone | 51 |
| POST /auth/patient/register | Duplicate Aadhaar in the same hospital | 409 | Patient with this Aadhaar already exists. UID: {patient_uid} | Ask the hospital. Do not display the other UHID | `patient_service.py` 77–79 |
| POST /auth/patient/register | Password shorter than 8 or longer than 72 | 422 | validation array | Fix password | 30 |
| POST /auth/patient/register | gender outside 1–4 | 422 | validation array | Fix gender | 32 |
| POST /auth/login | Wrong password, unknown email, deleted user | 401 | Invalid email or password | Show message | `auth.py` 243, 255 |
| POST /auth/login | Inactive | 403 | Account is deactivated | Block | 268 |
| POST /auth/login | Inactive hospital | 403 | Hospital is inactive | Show message | 271–276 |
| POST /auth/login | No tenant | 403 | This account is not linked to a hospital | Show message | 274 |
| POST /auth/logout | Success path only after auth | — | see shared | — | |
| POST /auth/refresh | Bad, expired, reused, or rotated-away refresh token | 401 | Invalid or expired refresh token | Force login. Do not retry the same refresh token | `auth.py` 357–397, `_rotate_refresh_nonce` 100–121 |
| POST /auth/refresh | Inactive | 403 | Account is deactivated | Block | 384 |
| POST /auth/refresh | Inactive hospital / no hospital | 403 | Hospital is inactive / This account is not linked to a hospital | Show message | 399–405 |
| POST /auth/forgot-password | Unknown email | 200 | body `message`: If an account exists for that email, a code is on its way. | Same UI as success | `auth.py` 186 |
| POST /auth/forgot-password | Invalid email | 422 | validation array | Fix email | EmailStr |
| POST /auth/forgot-password/verify | Wrong, expired, or unknown code | 400 | The code is invalid or has expired. | Ask for a new code | `password_otp_service.py` 124, 137, 143 |
| POST /auth/forgot-password/verify | Too many verify attempts | 429 | Please wait a few minutes before trying again. | Wait and retry | 120 |
| POST /auth/forgot-password/verify | OTP length not 6 | 422 | validation array | 6 digits | `schemas.py` 67 |
| POST /auth/forgot-password/confirm | Passwords differ | 422 | Passwords do not match. | Re-enter | `password_otp_service.py` 162 |
| POST /auth/forgot-password/confirm | Bad or expired verification token, inactive user | 400 | The code is invalid or has expired. | Restart forgot-password | 175, 183 |
| POST /auth/change-password | Wrong current password | 401 | Current password is incorrect | Re-enter | `auth_service.py` 99 |
| POST /auth/change-password | New password equals email | 422 | New password cannot be your email address. | Pick another | 104 |
| POST /auth/change-password | New equals current | 422 | Choose a different password. | Pick another | 107 |
| GET /auth/me | User row missing | 404 | User not found | Login again | `auth.py` 442 |
| GET /patient/departments/{id}/doctors | Unknown department | 404 | Department not found | Refresh departments | `opd_helpers.py` 84 |
| GET /patient/doctors/{id}/slots | Doctor not in department | 404 | Doctor not found in the selected department | Refresh doctors | 109 |
| GET /patient/doctors/{id}/slots | `date` not ISO | 500 | plain text `Internal Server Error` | Send `YYYY-MM-DD`. Gap | `appointment_service.py` 1205 |
| GET slots / doctors | Path id not an integer | 422 | validation array | Do not call | FastAPI |
| POST /patient/appointments | Time already passed | 400 | Cannot book a time that has already passed | Pick a future slot | `appointment_service.py` 855 |
| POST /patient/appointments | Doctor not working that weekday | 400 | The hospital is closed for this doctor on the selected day. | Pick another day | 840 |
| POST /patient/appointments | Patient admitted | 409 | Patient is currently admitted in IPD | Stop booking | 863 |
| POST /patient/appointments | Already booked that IST day | 409 | Patient already has an appointment on this date | Show existing appointment | 874 |
| POST /patient/appointments | Doctor/department mismatch | 404 | Doctor not found in the selected department | Refresh | helper |
| GET/POST `/patient/appointments/{id}/*` | Not this patient’s appointment | 404 | Appointment not found | Do not reveal existence | `patient_portal_service.py` 284 |
| POST `.../pay` | Bill not created | 404 | Create the bill before paying | Call create-bill first | 373 |
| POST pay (appointment or billing) | Mode disabled | 403 | `{Label} payment is disabled by Administrator.` | Pick another mode | `opd_settings_service.py` 326 |
| POST pay | Insurance, no provider | 403 | Insurance payment requires an active insurance provider. | Pick another mode | 333 |
| POST pay | Already paid | 400 | Bill is already fully paid | Refresh bill | `opd_service.py` 1071 |
| POST pay | Amount too high | 400 | Amount exceeds balance due ({amount}) | Cap the amount | 1073 |
| POST pay | `paid_amount` ≤ 0 or missing | 422 | validation array | Fix amount | `patient_portal_schema.py` 25 |
| PATCH /patient/me | Unknown field | 422 | validation array, type extra_forbidden | Send only allowed fields. Nothing is saved | `patient_profile_schema.py` 20 |
| PATCH /patient/me | Empty or null phone | 422 | Phone cannot be empty | Keep the old phone | `patient_profile_service.py` 121 |
| PATCH /patient/me | Phone under 10 digits | 422 | Phone must be at least 10 digits | Fix phone | 102 |
| PATCH /patient/me | Bad blood group | 422 | validation array; msg contains `Blood group must be one of: A+, A-, AB+, AB-, B+, B-, O+, O-` | Use the list | schema 39 |
| GET billing OPD invoice or POST billing pay | Visit missing, cancelled, or not this patient | 404 | Bill not found | Refresh bills | `patient_billing_service.py` 198 |
| GET billing IPD invoice | Not final or not this patient | 404 | Bill not found | Refresh bills | 221 |
| GET billing IPD invoice | Bill vanished inside builder | 404 | IPD bill not found | Refresh | `ipd_service.py` 1985 |
| POST /patient/reports/uploads | Blank title | 422 | Title is required | Require a title | `patient_reports_service.py` 257 |
| POST uploads | No filename | 400 | Uploaded file must include a filename | Re-pick file | 260 |
| POST uploads | Bad extension | 400 | Only PDF, JPG, JPEG and PNG files are allowed | Restrict picker | 266 |
| POST uploads | Empty file | 400 | Uploaded file is empty | Re-pick | 273 |
| POST uploads | Over 10 MB | 400 | File size exceeds 10 MB | Compress | 275 |
| POST uploads | Cannot write disk | 500 | Failed to save file | Retry | 286 |
| GET lab report or file | Not this patient | 404 | Lab report not found | Refresh list | 139, 190 |
| GET lab file | No stored path | 404 | No file uploaded | Hide download | 192 |
| GET lab or upload file | Path missing on disk | 404 | File not found | Tell user the file is unavailable | 68, 196, 332 |
| GET/DELETE upload | Not this patient | 404 | Upload not found | Refresh list | 242, 328, 355 |

Cross-tenant access does not have its own status. Tenant is taken from the token (`db.info["tenant_id"]`). A patient cannot pass another `tenant_id`. Foreign ids in the same hospital return the 404 messages above.

Empty string on required JSON strings: Pydantic `string_too_short` **422** where `min_length` is set (`first_name`, `phone`, `password`, `hospital_code`, `otp`, `verification_token`). `UserLogin.password` has **no** min length, so `""` reaches the hasher and returns **401** `Invalid email or password` if it does not match.

Whitespace-only email fails EmailStr (**422**). Whitespace-only `hospital_code` can pass `min_length=1` and then fail **404** `Hospital not found` after strip. Whitespace-only register `phone` fails min_length 10 if the raw string is shorter than 10; a 10-space string fails the digit check with **422** `Phone must be at least 10 digits`.

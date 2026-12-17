# Confirmed defects (targeted verification)

Static scan: 405 APIs, 124 heuristic root causes, 6 unresolved calls. This note covers only checks that were read in source. It is not a re-audit of all 405 APIs. A smaller flag count is not a security claim.

Centralized handlers: HTTP 5xx details are replaced with an allowlisted sentence. HTTP 4xx `detail` is returned to the client.

## Confirmed

### D-01 Aadhaar collision returns another patient's UHID

- Affected: patient registration paths that call `create_patient_record` (OPD/IPD desk registration).
- Location: `Services/patient_service.py` `_ensure_aadhaar_unique`, lines 67–80.
- Current: HTTP 409 `Patient with this Aadhaar already exists. UID: {existing.patient_uid}`.
- Expected: 409 that does not include the other patient's UHID.
- Evidence: `detail=f"... UID: {existing.patient_uid}"`. Status is 409, so the centralized 5xx redaction does not apply.
- Severity: high (cross-patient identifier exposure).
- Fix: fixed sentence, no UID.
- Tests: duplicate Aadhaar returns 409 and the body does not contain the existing `patient_uid`.
- Classification: confirmed defect.

### D-02 Concurrent duplicate email becomes HTTP 500

- Affected: `register_patient_account` and any user create that checks email then inserts.
- Location: `Services/auth_service.py` `register_patient_account` (select then insert, no `IntegrityError` handler). `Models/user.py` `email` is `unique=True`.
- Current: two requests can both pass the select. The loser hits the unique index. That exception is not an `HTTPException`, so the client gets the generic 500. The SQL text is not returned.
- Expected: 409 `Email already registered`, same as the select path.
- Severity: high (runtime failure on a real race; message is already safe).
- Fix: catch `IntegrityError`, roll back, return 409.
- Tests: two inserts of the same email; the second response is 409, not 500.
- Classification: confirmed defect.

### D-03 Uploads trust the filename extension

- Affected: profile image uploads (accountant, admin, doctor, nurse, IPD, OPD billing, lab, pharmacy, receptionist, manager, CRM, legal finance, platform admin).
- Location: `Services/*_profile_service.py`, `Path(file.filename).suffix.lower()`.
- Current: extension and size are checked. File bytes are not checked against the declared type.
- Expected: reject content that does not match an allowed image type.
- Severity: medium.
- Fix: check a short magic-byte prefix before saving.
- Tests: `.png` name with non-image bytes is rejected.
- Classification: confirmed defect.

### D-04 Current-password length is unbounded

- Affected: login and change-password schemas, including accountant.
- Location: `Schemas/schemas.py` `UserLogin.password`, `ChangePasswordRequest.current_password`; `Schemas/accountant_profile_schema.py` `AccountantPasswordChange.current_password`. `new_password` is bounded (8–72 or 8–128).
- Current: an arbitrarily long current password is accepted by the schema and hashed/compared.
- Expected: the same max length as `new_password`.
- Severity: low (availability / inconsistency, not an auth bypass).
- Fix: `max_length` on current password and login password.
- Tests: password longer than the max returns 422.
- Classification: confirmed defect.

## Not defects

### API-0284 `opd_service.get_patient_record`

- Location: `Services/opd_service.py` line 46 assigns `get_patient_record = h.get_patient_record`. The function is `Services/opd_helpers.py` `get_patient_record`. `Routers/opd.py` `get_patient` calls it.
- Classification: auditor limitation. The assignment is not a `def`, so the call graph missed it.

### API-0396–API-0400 `DocumentTypeOut.from_row`

- Location: `client_documents/Schemas/document_type_schema.py` lines 41–54, `@classmethod from_row`.
- Classification: auditor limitation. The method exists. The analyzer does not follow methods on an imported class.

## Not confirmed in this pass

| ID | Condition | Classification |
|---|---|---|
| S-01 | Invalid appointment slot date returns 500 | requires verification. `create_appointment` returns 400 for a past slot and a closed day. No uncaught date parse was found on that path. |
| S-02 | Blank payment mode stored | requires verification. `opd_settings_service.validate_payment_mode` returns immediately when the mode is empty (lines 316–318). `opd_helpers.validate_payment_mode` rejects unknown modes with 400. Which endpoints use only the settings helper was not fully traced. |
| S-05 | Patient registration field rules | requires verification. Not re-checked field by field. |
| S-07 | Forgot-password vs change-password rules | requires verification. Confirm schema bounds new passwords at 8–72. The forgot flow's extra rules were not compared. |
| S-09 | Missing OpenAPI error responses | documentation gap. Not a runtime defect. |
| Prioritized report | 124 root causes, 0 confirmed static patterns | false positive as vulnerabilities. They are missing `maxLength`, missing numeric bounds, or “upload handler present”. |

## Heuristic findings left unverified

The 124 grouped rows in `DEDUPLICATED_ISSUES.json` were not treated as defects. Missing `maxLength` was not classified as a vulnerability.

# Password screens still missing on the frontend

The backend forgot-password and reset-password APIs are done for every active role (hospital staff, patients, and platform roles). The app does not call them yet. Change password already works for the four platform profiles only.

Base path in local dev is the Vite proxy: `/api` is stripped before it reaches the backend. Call `/api/auth/...` from the app.

## 1. Wire the existing Forgot password form

`src/pages/landing/LoginPage.jsx` already has a forgot-password step. On submit it waits 800 ms and shows "sent". It never calls the API.

Replace that timeout with:

`POST /api/auth/forgot-password`

```json
{ "email": "user@example.com" }
```

Success is always HTTP 200, including when the address is unknown, inactive, or deleted:

```json
{ "message": "If an account exists for that email, a reset link is on its way." }
```

Show that same message. Do not say whether the account exists.

The email contains a link to `{FRONTEND_URL}/reset-password?token=...`. The token expires in 30 minutes.

## 2. Add a reset-password page

There is no route or page for `/reset-password`. Add one that reads `token` from the query string and posts:

`POST /api/auth/reset-password`

```json
{ "token": "<from the link>", "password": "<new password>" }
```

Rules the API enforces:

- Token length 20 to 200 characters.
- Password length 8 to 72 characters.

Success:

```json
{ "message": "Password updated. Sign in with the new password." }
```

Then send the user to the normal login page.

Errors:

| Status | Meaning |
|---|---|
| 400 | Token is missing, already used, or expired. Ask them to request a new link. |
| 422 | Password is too short or too long, or the token field is empty. |

One token works once. After a successful reset, older sessions for that user are signed out.

## 3. Patient login

`src/pages/landing/PatientLoginPage.jsx` uses `<a href="#forgot">`. That stays on the same page and does not start a reset.

Point it at the same forgot-password form and the same two endpoints. Patients are included in the backend flow. There is no separate patient reset API.

## 4. Roles

Forgot and reset use the same two endpoints for every active login: admin, manager, doctor, nurse, opd billing, IPD, pharmacist, lab technician, receptionist, patient, platform admin, CRM, accountant, and legal finance.

No role picker is required. The backend finds the account from the email.

## 5. Change password

Any signed-in role, including patients and hospital staff, can call:

`POST /api/auth/change-password`

Header: `Authorization: Bearer <access_token>`

```json
{ "current_password": "...", "new_password": "..." }
```

`new_password` must be 8 to 72 characters and must differ from the current password.

| Status | Meaning |
|---|---|
| 200 | `{ "message": "Password updated. Sign in again." }` The token just used is no longer valid. |
| 401 | Current password is wrong, or the caller is not signed in. |
| 422 | New password is too short, too long, or the same as the current password. |

The four platform profile screens may keep calling their own `/password` routes. Those routes do the same work. New screens should use `/api/auth/change-password`.

## 6. What not to build

- Do not add a second forgot-password or reset-password API. `/auth/forgot-password` and `/auth/reset-password` are the only pair.
- Do not show a different error when the email is not registered.
- Do not put the reset token in local storage. Read it from the link query once and send it in the POST body.

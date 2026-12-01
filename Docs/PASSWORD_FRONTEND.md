# Password screens

Two password features exist. There is no reset-password page and no reset-password API.

Base path in local dev is the Vite proxy: `/api` is stripped before it reaches the backend.

## 1. Forgot password

Any active account uses the same three calls. The login form collects the email, then the code, then the new password. Patients open the same form from `/login?forgot=1`.

`POST /api/auth/forgot-password`

```json
{ "email": "user@example.com" }
```

Success is always HTTP 200, including when the address is unknown, inactive, or deleted:

```json
{ "message": "If an account exists for that email, a code is on its way." }
```

Show that same message. Do not show a different error when the address is unknown or when the person has asked too often. The email contains a 6-digit code that expires in 10 minutes. A new code cancels the previous unused code. More than 3 requests for the same address in 15 minutes still return this message, and no new email is sent.

`POST /api/auth/forgot-password/verify`

```json
{ "email": "user@example.com", "otp": "123456" }
```

Success:

```json
{ "verification_token": "<use once on the next call>" }
```

HTTP 400 means the code is missing, already used, or expired. Five wrong codes burn the current code. The token is held in memory for the next step only. Do not store it.

`POST /api/auth/forgot-password/confirm`

```json
{
  "verification_token": "<from verify>",
  "password": "<new password>",
  "confirm_password": "<same password>"
}
```

The password must be 8 to 72 characters and both fields must match.

Success:

```json
{ "message": "Password updated. Sign in with the new password." }
```

HTTP 400 means the verification already expired or was used. Older sessions for that user are signed out.

## 2. Change password

Any signed-in role can call:

`POST /api/auth/change-password`

Header: `Authorization: Bearer <access_token>`

```json
{ "current_password": "...", "new_password": "..." }
```

`new_password` must be 8 to 72 characters and must differ from the current password. The current password is checked before the update.

| Status | Meaning |
|---|---|
| 200 | `{ "message": "Password updated. Sign in again." }` The token just used is no longer valid. |
| 401 | Current password is wrong, or the caller is not signed in. |
| 422 | New password is too short, too long, or the same as the current password. |

The four platform profile screens may keep calling their own `/password` routes. Those routes do the same work.

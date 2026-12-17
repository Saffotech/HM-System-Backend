# Frontend and mobile actions

No per-operation client behavior is assigned. The shared envelope is the only contract that is safe to document now.

| Situation | What the client can rely on today | Action |
|---|---|---|
| `errors` has one item | `detail` equals that item's `message` | Show the message on `errors[0].field` when the field exists on the form |
| `errors` has several items | `detail` is `Request validation failed` | Show each `errors[].message` on its field |
| `code` is `UNAUTHORIZED` and the body is from a login or password call | The `detail` string is the one that call raised. Login and change-password do not share one sentence | Do not treat every 401 as "session expired" |
| Access token rejected by `get_current_user` | Detail is `Could not validate credentials` with `WWW-Authenticate: Bearer` | Refresh only when a refresh token still exists. This audit did not re-read the refresh route's failure branches |
| `code` is `PERMISSION_DENIED` | `detail` is the permission or module sentence | Keep the user on the screen. Do not log them out |
| `code` is `DUPLICATE_HOSPITAL` | Matches are `meta.matches`, not `detail.matches` | CRM only. Do not use this shape on other 409 responses |
| `code` is `INTERNAL_SERVER_ERROR` | Generic sentence | Do not retry a payment or other non-idempotent POST automatically |
| HTTP 204 or the blocked upload 404 | Empty body | Do not parse JSON |

Screen-level toasts, dialogs, and redirects for OPD, IPD, pharmacy, and the other modules are remaining work.

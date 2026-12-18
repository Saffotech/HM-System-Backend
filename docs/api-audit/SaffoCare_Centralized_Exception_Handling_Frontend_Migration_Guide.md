# SaffoCare frontend migration guide

Backend branch `feature/centralized-error-handling`. Documentation only.

Change these four files. No new imports.

- `HM-frontend-Side/src/shared/api/client.js`
- `HM-frontend-Side/src/features/Platform Admin/shared/api/platformErrors.js`
- `HM-frontend-Side/src/features/Platform Admin/shared/api/platformHttp.js`
- `HM-frontend-Side/src/features/Platform Admin/panels/crm/workspace/CrmWorkspace.jsx`

`docs/api-audit/generated/api_inventory.json` is not in this workspace. The error table below is the shared handler plus cited business sentences, not one invented row per API.

---

## 1. `client.js`

### 1.1 DELETE `parseDetail`

Function `parseDetail`, lines 52–56.

DELETE

```javascript
function parseDetail(detail) {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg;
  return null;
}
```

It keeps only the first legacy `msg` and drops `errors`, `code`, and `meta`. Every later `parseDetail(...)` call in this file is replaced in the sections below.

### 1.2 INSERT helpers before `httpFailure`

Insert immediately before `function httpFailure` (line 190).

```javascript
const SAFE_RETRY_METHODS = new Set(['GET', 'HEAD', 'OPTIONS']);
const WRONG_CURRENT_PASSWORD = /current password is incorrect/i;

function fieldFromLoc(loc) {
  const skip = new Set(['body', 'query', 'path', 'header', 'cookie']);
  const parts = (Array.isArray(loc) ? loc : []).map(String).filter((part) => !skip.has(part));
  return parts.join('.') || 'request';
}

function normalizeErrorBody(body) {
  if (!body || typeof body !== 'object') {
    return { detail: null, code: '', errors: [], meta: null };
  }
  const detail = body.detail;
  if (Array.isArray(body.errors) && body.errors.length) {
    const errors = body.errors
      .filter((item) => item && typeof item.message === 'string' && item.message.trim())
      .map((item) => ({
        field: typeof item.field === 'string' && item.field.trim() ? item.field.trim() : 'request',
        message: item.message.trim(),
      }));
    return {
      detail: typeof detail === 'string' && detail.trim() ? detail.trim() : 'Request validation failed',
      code: typeof body.code === 'string' ? body.code : '',
      errors,
      meta: body.meta && typeof body.meta === 'object' ? body.meta : null,
    };
  }
  if (Array.isArray(detail)) {
    const errors = detail
      .map((item) => {
        const message = String(item?.msg || '').replace(/^Value error,\s*/i, '').trim();
        return message ? { field: fieldFromLoc(item.loc), message } : null;
      })
      .filter(Boolean);
    if (errors.length) {
      return {
        detail: errors.length === 1 ? errors[0].message : 'Request validation failed',
        code: '',
        errors,
        meta: null,
      };
    }
  }
  if (typeof detail === 'string') {
    return {
      detail: detail.trim() || null,
      code: typeof body.code === 'string' ? body.code : '',
      errors: [],
      meta: body.meta && typeof body.meta === 'object' ? body.meta : null,
    };
  }
  if (detail && typeof detail === 'object' && Array.isArray(detail.matches)) {
    return {
      detail: typeof detail.message === 'string' && detail.message.trim()
        ? detail.message.trim()
        : 'This hospital matches an existing lead or a hospital that is already registered.',
      code: 'DUPLICATE_HOSPITAL',
      errors: [],
      meta: { matches: detail.matches },
    };
  }
  return { detail: null, code: typeof body.code === 'string' ? body.code : '', errors: [], meta: null };
}

function attachNormalized(err, normalized) {
  err.detail = normalized.detail;
  if (normalized.code) err.code = normalized.code;
  err.errors = normalized.errors;
  err.meta = normalized.meta;
  const fieldErrors = {};
  const unmappedErrors = [];
  normalized.errors.forEach((item) => {
    if (!item.field || item.field === 'request' || item.field === 'body') unmappedErrors.push(item);
    else fieldErrors[item.field] = item.message;
  });
  err.fieldErrors = fieldErrors;
  err.unmappedErrors = unmappedErrors;
  return err;
}
```

Keeps every legacy validation item and every new `errors` item. `body` and `request` go to `unmappedErrors`.

Related: all hospital API errors, including 422 field lists and 409 `DUPLICATE_HOSPITAL`.

### 1.3 REPLACE `httpFailure`

Function `httpFailure`, lines 190–206.

CURRENT CODE

```javascript
  const detail = parseDetail(body?.detail);
  const err = new Error(fallbackMessage || 'Request failed');
  err.status = response.status;
  err.detail = detail;
  err.method = method;
```

and later `err.message = detail || body?.message || err.message`.

REPLACE WITH

```javascript
  const normalized = normalizeErrorBody(body);
  const err = new Error(fallbackMessage || 'Request failed');
  err.status = response.status;
  err.method = method;
  attachNormalized(err, normalized);
```

and `err.message = normalized.detail || body?.message || err.message` in both places that used `detail`.

Leave the status `category` branches and `noteFailure` as they are. Empty JSON already becomes `{}` at line 261.

Related: 400, 404, 409, 422, 429, 5xx on hospital calls.

### 1.4 REPLACE the start of the `apiClient` 401 block

Function `apiClient`, lines 263–273.

CURRENT CODE

```javascript
  if (response.status === 401) {
    const detail = parseDetail(body.detail);
    if (isLoginRequest || isRefreshRequest || isLogoutRequest) {
      const err = new Error(
        detail || (isRefreshRequest || isLogoutRequest
          ? 'Session expired. Please sign in again.'
          : 'Invalid email or password')
      );
      err.status = 401;
      err.detail = detail;
      throw err;
    }
```

REPLACE WITH

```javascript
  if (response.status === 401) {
    const normalized = normalizeErrorBody(body);
    const detail = normalized.detail;
    const wrongCurrentPassword = WRONG_CURRENT_PASSWORD.test(detail || '');
    if (isLoginRequest || isRefreshRequest || isLogoutRequest || wrongCurrentPassword) {
      const message = detail || (isRefreshRequest || isLogoutRequest
        ? 'Session expired. Please sign in again.'
        : 'Invalid email or password');
      if ((isRefreshRequest || isLogoutRequest) && !skipSessionLogout && authToken) {
        const sessionUser = loadAuthSession()?.user;
        if (!isLegacyDemoSession(sessionUser, authToken)) {
          endHospitalSession(message, sessionUser?.role, false);
        }
      }
      const err = new Error(message);
      err.status = 401;
      attachNormalized(err, normalized);
      throw err;
    }
```

`POST /auth/login` stays on the form (`Invalid email or password`, `Routers/auth.py`). `POST /auth/change-password` with `Current password is incorrect` (`Services/auth_service.py` line 117) stays on the form. Refresh and logout 401 end the session and do not refresh again. Public upload 401 is not this client. It uses `anonymous: true` in `publicDocumentUploadApi.js`.

### 1.5 REPLACE the refresh replay

Function `apiClient`, lines 284–290. The same three lines exist in `apiSessionRequest` at lines 376–381.

CURRENT CODE

```javascript
      if (newToken) {
        return apiClient(endpoint, {
          ...options,
          token: newToken,
          _retriedAfterRefresh: true,
        });
      }
```

REPLACE WITH

```javascript
      if (newToken && SAFE_RETRY_METHODS.has(requestMethod(options))) {
        return apiClient(endpoint, {
          ...options,
          token: newToken,
          _retriedAfterRefresh: true,
        });
      }
      if (newToken) {
        const err = new Error('Your session was renewed. Submit this action again.');
        err.status = 401;
        err.code = 'RETRY_SKIPPED';
        err.detail = detail;
        throw err;
      }
```

In `apiSessionRequest`, call `apiSessionRequest` instead of `apiClient`. `detail` is already in scope there (line 372).

GET, HEAD, and OPTIONS retry once. POST, PUT, PATCH, and DELETE do not. Payment and file upload are not sent twice. After `RETRY_SKIPPED` on a payment, the user rechecks the existing bill before paying again.

### 1.6 REPLACE remaining `parseDetail` calls

`apiClient` 403 block, line 311, and `apiSessionRequest` lines 372 and 407.

CURRENT CODE

```javascript
    const detail = parseDetail(body.detail);
```

REPLACE WITH

```javascript
    const normalized = normalizeErrorBody(body);
    const detail = normalized.detail;
```

On each `new Error` in those blocks, add `attachNormalized(err, normalized)` before `throw err`.

---

## 2. `platformErrors.js`

### 2.1 REPLACE the constructor parameter list

`PlatformApiError`, lines 1–8.

CURRENT CODE

```javascript
  constructor(message, { status = 0, detail = null, fieldErrors = null, code = "" } = {}) {
```

REPLACE WITH

```javascript
  constructor(message, { status = 0, detail = null, fieldErrors = null, code = "", meta = null, unmappedErrors = null } = {}) {
```

ADD after `this.code = code`:

```javascript
    this.meta = meta;
    this.unmappedErrors = unmappedErrors;
```

### 2.2 INSERT at the start of `parseErrorBody`

Function `parseErrorBody`, after line 17 (`const detail = body?.detail;`), before the existing `status === 422 && Array.isArray(detail)` branch. Do not delete that branch. It already maps every legacy item.

```javascript
  if (Array.isArray(body?.errors) && body.errors.length) {
    const fieldErrors = {};
    const unmappedErrors = [];
    body.errors.forEach((item) => {
      const message = cleanMessage(item?.message);
      if (!message) return;
      const field = typeof item?.field === "string" ? item.field.trim() : "";
      if (!field || field === "request" || field === "body") unmappedErrors.push({ field: field || "request", message });
      else fieldErrors[field] = message;
    });
    const message = typeof detail === "string" && detail.trim() ? detail.trim() : "Check the highlighted fields.";
    return { message, detail: typeof detail === "string" ? detail : message, fieldErrors, code: body.code || "", meta: body.meta ?? null, unmappedErrors };
  }
  if (detail && typeof detail === "object" && !Array.isArray(detail) && Array.isArray(detail.matches)) {
    const message = typeof detail.message === "string" && detail.message.trim()
      ? detail.message.trim()
      : "This hospital matches an existing lead or a hospital that is already registered.";
    return { message, detail: message, fieldErrors: null, code: "DUPLICATE_HOSPITAL", meta: { matches: detail.matches }, unmappedErrors: [] };
  }
```

`cleanMessage` is already in this file. New `errors[]` and legacy `{ matches }` are handled. The old 422 array path stays for an old backend.

---

## 3. `platformHttp.js`

### 3.1 REPLACE the successful-refresh return

Function `executePlatformRequest`, lines 118–122.

CURRENT CODE

```javascript
    if (refreshed && deps.auth.getAccessToken() === refreshed) {
      return executePlatformRequest(endpoint, { ...options, token: refreshed, _retried: true }, deps);
    }
```

REPLACE WITH

```javascript
    const methodName = String(method || "GET").toUpperCase();
    if (refreshed && deps.auth.getAccessToken() === refreshed) {
      if (methodName === "GET" || methodName === "HEAD" || methodName === "OPTIONS") {
        return executePlatformRequest(endpoint, { ...options, token: refreshed, _retried: true }, deps);
      }
      throw new PlatformApiError("Your session was renewed. Submit this action again.", {
        status: 401,
        detail: typeof parsed.detail === "string" ? parsed.detail : null,
        code: "RETRY_SKIPPED",
      });
    }
```

Leave the `invalidPasswordKeepsSession` block (lines 105–116) and `refreshAccessToken` (lines 42–59) unchanged. Wrong current password still throws `invalid_password` and does not refresh. `anonymous: true` still skips refresh, so public upload 401 (`Upload token required`, `Invalid upload link`) stays on that page.

### 3.2 REPLACE the non-OK throw

Lines 140–144.

CURRENT CODE

```javascript
    throw new PlatformApiError(interpreted.message, {
      status: response.status,
      detail: interpreted.detail,
      fieldErrors: interpreted.fieldErrors,
    });
```

REPLACE WITH

```javascript
    throw new PlatformApiError(interpreted.message, {
      status: response.status,
      detail: interpreted.detail,
      fieldErrors: interpreted.fieldErrors,
      code: interpreted.code || "",
      meta: interpreted.meta ?? null,
      unmappedErrors: interpreted.unmappedErrors ?? null,
    });
```

---

## 4. `CrmWorkspace.jsx`

Function `onCreate`, lines 321–324.

CURRENT CODE

```javascript
              if (error?.status === 409 && error?.detail?.matches) {
                const duplicate = new Error(error.message);
                duplicate.matches = conflictMatches(error.detail);
                throw duplicate;
              }
```

REPLACE WITH

```javascript
              const matches = error?.meta?.matches || error?.detail?.matches;
              if (error?.status === 409 && Array.isArray(matches)) {
                const duplicate = new Error(error.message);
                duplicate.matches = conflictMatches({ matches });
                throw duplicate;
              }
```

Do not edit `conflictMatches` (lines 38–57). It already reads `matches`. New body is `code` `DUPLICATE_HOSPITAL` and `meta.matches` (`Services/lead_service.py`, `test_duplicate_hospital_meta_matches`). Legacy `detail.matches` still works.

Unmapped field text, when a form later reads `unmappedErrors`: `Some of the information could not be matched to a field. Review the form and try again.` Hospital forms do not read API `fieldErrors` today. Wiring them is optional. `ChangePasswordSection.jsx` lines 112–116 already show the current-password sentence once `apiClient` stops logging the user out.

---

## 5. Error reference

Handler map is source-verified in `http_errors.py` `_STATUS_CODES`. Rows marked runtime-verified are asserted in `tests/test_error_handling.py`.

| Scenario | Status | Code | New body | Old body | Verification |
|---|---|---|---|---|---|
| Missing bearer | 401 | `UNAUTHORIZED` | string `detail`, `errors` `[]` | string `detail` | runtime, `test_missing_token` |
| Bad or expired access token | 401 | `UNAUTHORIZED` | `Could not validate credentials` | same sentence | runtime, `test_invalid_and_expired_tokens` |
| Login failure | 401 | `UNAUTHORIZED` | `Invalid email or password` | same sentence | source, `Routers/auth.py` |
| Wrong current password | 401 | `UNAUTHORIZED` | `Current password is incorrect` | same sentence | source, `auth_service.py` line 117 |
| One validation error | 422 | `VALIDATION_ERROR` | `detail` and `errors[0].message` are `Invalid blood group` | `detail: [{loc, msg}]` | runtime |
| Several validation errors | 422 | `VALIDATION_ERROR` | `detail` `Request validation failed`, one `errors` item per field | validation array | runtime |
| Malformed JSON | 422 | `VALIDATION_ERROR` | field `body`, `Request body is not valid JSON` | validation item | runtime |
| Permission or module denial | 403 | `PERMISSION_DENIED` | `Module access denied: opd` | same sentence | runtime |
| Unknown route | 404 | `NOT_FOUND` | string `detail` | framework text | runtime |
| Wrong method | 405 | `METHOD_NOT_ALLOWED` | string `detail` | framework text | runtime |
| Duplicate email | 409 | `CONFLICT` | `Email already registered` | same sentence | source, `auth_service.py` |
| Duplicate Aadhaar | 409 | `CONFLICT` | `A patient with this Aadhaar already exists.` | same sentence | source, `patient_service.py` |
| Duplicate hospital | 409 | `DUPLICATE_HOSPITAL` | `meta.matches` | object `detail.matches` | runtime, `test_duplicate_hospital_meta_matches` |
| Disallowed upload | 422 | `VALIDATION_ERROR` | `This file type is not allowed.` | same sentence | source, `public_document_service.py` |
| Empty upload bearer | 401 | `UNAUTHORIZED` | `Upload token required` | same sentence | source, `client_documents/dependencies.py` |
| Unknown upload token | 401 | `UNAUTHORIZED` | `Invalid upload link` | same sentence | source, `load_public` |
| Documents disabled | 503 | `SERVICE_UNAVAILABLE` | `Client document requests are disabled.` | same sentence | source, allowlist |
| Rate limit | 429 | `RATE_LIMIT_EXCEEDED` | string `detail`, `Retry-After` kept | string `detail` | runtime |
| Uncaught exception | 500 | `INTERNAL_SERVER_ERROR` | `Something went wrong. Please try again later.` | possible traceback | runtime, `test_unexpected_exception_is_generic` |

Show `detail` or `errors[].message`. Do not show the raw object. Do not branch on `UNAUTHORIZED` alone. Use the URL and the current-password sentence.

The same rows are in `docs/api-audit/API_Error_Scenarios.csv`.

---

## 6. Test checklist

1. Two-field legacy 422 array fills two `fieldErrors` entries, not one.
2. New 422 `errors` array does the same.
3. Login 401 does not refresh or clear the session.
4. `Current password is incorrect` stays on `ChangePasswordSection` and does not call logout.
5. Public upload 401 does not clear the platform session.
6. Refresh 401 ends the session and does not call refresh again.
7. GET 401 refreshes once and retries once.
8. POST 401 stores the new token and does not send the POST again.
9. CRM 409 opens the dialog from `meta.matches` and from legacy `detail.matches`.
10. 500 shows only `Something went wrong. Please try again later.`
11. Success JSON is unchanged.

Ship this frontend before production returns only the new JSON shape.

## 7. Gaps

Per-API rows for all 405 operations are not listed. The inventory file is absent. Hospital screens still do not paint API `fieldErrors` under inputs. That is optional after this change. String `detail` toasts work once section 1 is in place.

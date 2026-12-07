# Module access — frontend

The backend is ready. The sample Module Access screen does not call it yet. Wire the screens below to these routes. Do not add a second account for the same person.

Local dev: the Vite proxy strips `/api`, so call `/api/modules/...` from the app. The backend path is `/modules/...`.

Every route needs `Authorization: Bearer <access_token>` and `Content-Type: application/json`.

## What to show after login

`POST /api/auth/login` and `GET /api/auth/me` now include:

```json
{
  "role": "lab_technician",
  "primary_role": "lab_technician",
  "primary_module": "lab",
  "grants": ["opd", "ipd"],
  "allowed_modules": [
    { "key": "lab", "label": "Lab Technician", "source": "primary" },
    { "key": "opd", "label": "OPD", "source": "grant" },
    { "key": "ipd", "label": "IPD", "source": "grant" }
  ]
}
```

- `role` and `primary_role` are the job title. Keep using `role` for the profile name and the first screen after login.
- Build the header module list from `allowed_modules` only. `source: "primary"` is the job. `source: "grant"` is an extra desk.
- There is no switch-module API. When the person picks OPD, the app opens the existing OPD screens and remembers that choice in the session. The hospital does not change.
- A lab technician with no grants has one item, `lab`. Do not show OPD, IPD, or the other desks as available.
- Admin, manager, patient, and platform accounts get `primary_module: null`, `grants: []`, and `allowed_modules: []`. Leave their current navigation as it is.
- After an admin changes someone's grants, that person should call `GET /api/auth/me` again (or sign in again) so the header list updates. API checks already see the new grants. The module list saved at login does not.

## Module keys

Use these keys in every request. Do not send Hospital Admin or Manager.

| key | Label | Existing screens to open |
|---|---|---|
| opd | OPD | opd_billing |
| ipd | IPD | ipd |
| doctor | Doctor | doctor |
| nurse | Nurse | nurse |
| pharmacy | Pharmacy | pharmacist |
| lab | Lab Technician | lab_technician |
| reception | Receptionist | receptionist |

## Manage Access screen

Opened from one row in the staff list.

1. `GET /api/modules/staff/{user_id}`
2. `GET /api/modules/catalog`
3. On save, `PUT /api/modules/staff/{user_id}`

The staff list API does not include assigned modules. Load them when Manage Access opens.

`GET /api/modules/staff/12` returns the same shape as login, plus `user_id`. Turn a toggle on when that key is in `grants`. Show the primary module as assigned and locked. It is not a grant, and sending it does nothing.

`GET /api/modules/catalog` returns every desk, whether this hospital offers it, and the active departments:

```json
{
  "modules": [
    {
      "key": "doctor",
      "label": "Doctor",
      "role_name": "doctor",
      "enabled": true,
      "needs_department": true,
      "department_kind": "doctor"
    },
    {
      "key": "lab",
      "label": "Lab Technician",
      "role_name": "lab_technician",
      "enabled": true,
      "needs_department": true,
      "department_kind": "lab"
    },
    {
      "key": "opd",
      "label": "OPD",
      "role_name": "opd_billing",
      "enabled": true,
      "needs_department": false,
      "department_kind": null
    }
  ],
  "departments": [
    { "id": 3, "name": "Cardiology", "code": "CARD", "kind": "doctor" },
    { "id": 8, "name": "Laboratory", "code": "LAB", "kind": "lab" }
  ]
}
```

Hide or disable a toggle when `enabled` is false. Hospital admin and manager can read the catalog. Other roles get 403.

When the admin turns on Doctor, show departments whose `kind` is `doctor`. When they turn on Lab Technician, show departments whose `kind` is `lab`. OPD, IPD, Nurse, Pharmacy, and Reception do not ask for a department.

`GET /api/modules/staff/{user_id}` also includes the person's current department and the same department list:

```json
{
  "user_id": 12,
  "primary_role": "nurse",
  "department": { "id": 4, "name": "Emergency", "code": "ER", "kind": "doctor" },
  "departments": [
    { "id": 3, "name": "Cardiology", "code": "CARD", "kind": "doctor" }
  ]
}
```

`department` is the person's general department. `department_assignments` is the department saved for Lab or Doctor, for example `{ "lab": [{ "id": 8, "name": "Laboratory", "code": "LAB", "kind": "lab" }] }`. Saving modules does not change the general department.

Save replaces the extra grants. It does not change the job title.

`PUT /api/modules/staff/12`

```json
{
  "module_keys": ["opd", "lab"],
  "department_assignments": { "lab": [8], "doctor": [3] }
}
```

Send only the extra desks that should stay on. An empty array clears every extra desk. The response is the updated access payload. Use it to refresh the row.

To turn one desk off without sending the full list:

`DELETE /api/modules/staff/12/opd`

The response is the updated access payload.

Errors:

| Status | Meaning |
|---|---|
| 400 | That desk is turned off for the hospital, or this account is not a staff desk (admin or manager). |
| 403 | The signed-in person is not a hospital admin or manager. |
| 404 | That user is not in this hospital. |
| 422 | `module_keys` contains a key that is not in the table above. |

## Registration

`POST /api/auth/register` takes the same body as today, plus an optional list:

```json
{ "module_keys": ["opd"] }
```

Omit `module_keys` and the person only has the primary role. The primary role is still `role_id`.

## Staff edit

`GET /api/modules/me` returns the same shape for the signed-in person. Staff screens use this. They do not call the admin staff route.

`PATCH /api/users/{user_id}` accepts optional `module_keys` with the other staff fields. Department picks go on `PUT /api/modules/staff/{user_id}`.

- Field omitted: grants stay as they are.
- Field present: grants are replaced, same rules as `PUT /api/modules/staff/{user_id}`.

Prefer the `/modules/staff` routes for the Manage Access dialog. Use `module_keys` on register and on staff edit only when that form already saves the person.

## Turning a desk off for the whole hospital

This is separate from one employee's toggles. Hospital admin only.

`PUT /api/modules/hospital`

```json
{ "modules": [ { "key": "ipd", "enabled": false } ] }
```

The response is the full catalog. A manager who calls this gets 403. Turning a desk off deletes every employee grant for that desk. If the primary desk is turned off, those people can still sign in, but that desk is missing from `allowed_modules`.

Until an admin saves a setting, every desk is enabled.

## What not to build

- Do not create a second user, email, or password so one person can open another desk.
- Do not store the module list or the current desk in a way that replaces the API. Read `allowed_modules` from login or `/me`.
- Do not show a combined dashboard. Choosing a module opens that module's existing screens.
- Do not add Hospital Admin or Manager to the toggle list.

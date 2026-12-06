# Module access API

Backend only. The frontend demo does not call these routes yet.

A person still has one primary role. Extra desks are grants. Hospital Admin and Manager are not desks that can be granted. A module that is turned off for the hospital cannot be granted, and existing grants for it are removed.

Postgres is the source of truth. Redis caches the resolved list for 60 seconds. If Redis is down, the API reads the database.

Header for every route below: `Authorization: Bearer <access_token>`.

## Login and current user

`POST /auth/login` and `GET /auth/me` add these fields. Existing fields stay.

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

`role` and `primary_role` are the job title. `source: "primary"` is that job. `source: "grant"` is an extra desk. `permissions` is the primary role's permissions plus the permissions of each granted desk, including the hospital's existing role-permission overrides. A person with no grants gets the same permissions as before.

If the hospital turns the primary desk off, `primary_module` is null and that desk is absent from `allowed_modules`. The account can still sign in.

Accounts that are not one of the seven desks (admin, manager, patient, platform roles) return `primary_module: null`, `grants: []`, and `allowed_modules: []`. Their permissions do not change.

## Module keys

| key | Opens the existing role |
|---|---|
| opd | opd_billing |
| ipd | ipd |
| doctor | doctor |
| nurse | nurse |
| pharmacy | pharmacist |
| lab | lab_technician |
| reception | receptionist |

## Hospital catalog

`GET /modules/catalog`

Hospital admin or manager. Other roles receive 403.

```json
{
  "modules": [
    { "key": "opd", "label": "OPD", "role_name": "opd_billing", "enabled": true }
  ]
}
```

No saved row means the module is enabled. This keeps current hospitals working.

`PUT /modules/hospital`

Hospital admin only.

```json
{ "modules": [ { "key": "ipd", "enabled": false } ] }
```

Returns the full catalog. 422 for an unknown key. 403 for a manager or another role.

## One employee's access

`GET /modules/staff/{user_id}`

Admin or manager, same hospital. 404 for a person in another hospital or a deleted person.

Response is the same shape as the login fields: `user_id`, `primary_role`, `primary_module`, `grants`, `allowed_modules`.

`PUT /modules/staff/{user_id}`

Replaces the extra grants. It does not change the primary role.

```json
{ "module_keys": ["opd", "ipd"] }
```

The primary desk is ignored if it is included. Unknown key is 422. A desk the hospital turned off is 400. Extra grants on an admin or manager account are 400.

`DELETE /modules/staff/{user_id}/{module_key}`

Removes one extra grant and returns the updated payload.

## Registration and staff edit

`POST /auth/register` accepts an optional `module_keys` array on the existing staff body. Omit it and the person has only the primary role.

`PATCH` staff update accepts optional `module_keys`. Sending it replaces extra grants. Omitting it leaves grants unchanged.

## Authorization

`PermissionChecker` allows an operation when the primary role or a granted desk includes that permission.

Routes that still compare the primary role name, such as `role == "doctor"`, do not open for a grant. New or updated routes that should follow the desk list should depend on `RequireModule("opd")` from `dependencies.py`. A missing desk returns 403 `Module access denied: opd`.

## Audit

Hospital changes write `module.hospital_update`. Replacing grants writes `module.grants_replace`. Revoking one grant writes `module.grant_revoke`.

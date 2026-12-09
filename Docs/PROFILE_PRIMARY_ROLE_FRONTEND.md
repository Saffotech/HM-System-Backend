# Profile and department

One note for the frontend. It covers the profile page after a module switch, and the department list on the admin Manage Access dialog.

## 1. Profile page

No new profile API. Keep calling the profile route for the screen that is open.

Examples: `GET /api/opd/profile`, `GET /api/nurse/profile`, `GET /api/ipd/profile`, and the doctor, lab, pharmacy, and reception profile routes.

A nurse who opens the OPD profile still calls `GET /api/opd/profile`. Name, email, employee ID, and joining date are the nurse's. The role name stays `nurse`.

```json
{
  "first_name": "Namita",
  "last_name": "Shetty",
  "email": "namita@mannot.com",
  "employee_id": "SC-1002",
  "joining_date": "2024-06-01",
  "role": { "id": 4, "name": "nurse" },
  "role_display": "Nurse · Primary",
  "primary_role": "nurse",
  "primary_role_label": "Nurse",
  "extra_modules": [
    { "key": "opd", "label": "OPD" }
  ]
}
```

`employee_id`, `joining_date`, qualification, experience, bio, languages, and shift come from the primary role.

| Box | Use this field |
|---|---|
| Role | `role_display` |
| Also open | labels in `extra_modules`, separated by commas |
| Employee ID | `employee_id` |
| Joining date | `joining_date` |

The Role box reads **Nurse · Primary**. Under it, show **Also open: OPD**. If `extra_modules` is empty, do not show "Also open".

Do not print `role.name` in the Role box. That value stays `nurse` for any check that compares the job title.

Do not call a different profile URL when the header module changes. Do not build the words "Nurse · Primary" in the app. The API sends `role_display`.

## 2. Department when the admin selects an extra module

`GET /api/modules/catalog` and `GET /api/modules/staff/{user_id}` both return the department list.

```json
{
  "modules": [
    {
      "key": "doctor",
      "label": "Doctor",
      "needs_department": true,
      "department_kind": "doctor"
    },
    {
      "key": "lab",
      "label": "Lab Technician",
      "needs_department": true,
      "department_kind": "lab"
    },
    {
      "key": "opd",
      "label": "OPD",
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

| Extra module turned on | Departments to show |
|---|---|
| Doctor | `departments` where `kind` is `doctor` |
| Lab Technician | `departments` where `kind` is `lab` |
| OPD, IPD, Nurse, Pharmacy, Reception | No department list |

`GET /api/modules/staff/{user_id}` also returns the department already saved on that person:

```json
{
  "user_id": 12,
  "primary_role": "nurse",
  "department": { "id": 4, "name": "Emergency", "code": "ER", "kind": "doctor" },
  "departments": [
    { "id": 3, "name": "Cardiology", "code": "CARD", "kind": "doctor" },
    { "id": 8, "name": "Laboratory", "code": "LAB", "kind": "lab" }
  ]
}
```

Show `department.name` on the person. That is not the picker list. `department` is null when the person has no department.

Saving extra modules does not change the person's general department. When Lab or Doctor is selected, send the picked department ids:

```json
{
  "module_keys": ["opd", "doctor"],
  "department_assignments": { "doctor": [3] }
}
```

The next staff read includes `department_assignments` so the dropdown can show the saved choice. The signed-in person loads the same data from `GET /api/modules/me`.

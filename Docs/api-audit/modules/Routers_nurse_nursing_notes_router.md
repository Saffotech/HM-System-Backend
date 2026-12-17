# Fields for `Routers.nurse_nursing_notes_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0219 GET `/nurse/notes`

Function `get_all_notes` in `Routers.nurse_nursing_notes_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |
| `allocated_only` | query | False | False | type=boolean |

## API-0220 POST `/nurse/notes`

Function `create_note` in `Routers.nurse_nursing_notes_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `appointment_id` | body | False | True | untyped in OpenAPI |
| `patient_id` | body | False | True | untyped in OpenAPI |
| `symptoms` | body | False | True | untyped in OpenAPI |
| `treatment_response` | body | False | True | untyped in OpenAPI |
| `additional_notes` | body | False | True | untyped in OpenAPI |

## API-0221 GET `/nurse/notes/search`

Function `search_notes` in `Routers.nurse_nursing_notes_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `patient_id` | query | False | True | untyped in OpenAPI |
| `patient_uid` | query | False | True | untyped in OpenAPI |
| `appointment_id` | query | False | True | untyped in OpenAPI |
| `name` | query | False | True | untyped in OpenAPI |
| `phone` | query | False | True | untyped in OpenAPI |
| `status` | query | False | True | untyped in OpenAPI |
| `nurse_id` | query | False | True | untyped in OpenAPI |
| `from_date` | query | False | True | untyped in OpenAPI |
| `to_date` | query | False | True | untyped in OpenAPI |
| `page` | query | False | False | type=integer; minimum=1 |
| `page_size` | query | False | False | type=integer; minimum=1; maximum=100 |
| `allocated_only` | query | False | False | type=boolean |

## API-0222 GET `/nurse/notes/{note_id}`

Function `get_note` in `Routers.nurse_nursing_notes_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `note_id` | path | True | False | type=integer; minimum=1 |

## API-0223 PUT `/nurse/notes/{note_id}`

Function `update_note` in `Routers.nurse_nursing_notes_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `note_id` | path | True | False | type=integer; minimum=1 |
| `symptoms` | body | False | True | untyped in OpenAPI |
| `treatment_response` | body | False | True | untyped in OpenAPI |
| `additional_notes` | body | False | True | untyped in OpenAPI |


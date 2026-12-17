# Fields for `Routers.lead_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0142 GET `/crm/leads`

Function `read_leads` in `Routers.lead_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0143 POST `/crm/leads`

Function `add_lead` in `Routers.lead_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `hospital_name` | body | True | False | type=string; minLength=3; maxLength=200 |
| `hospital_type` | body | False | False | type=string |
| `source` | body | True | False | type=string |
| `priority` | body | False | False | type=string |
| `contact_person` | body | True | False | type=string; minLength=1; maxLength=200 |
| `designation` | body | False | True | untyped in OpenAPI |
| `contact_phone` | body | True | False | type=string; maxLength=30 |
| `contact_email` | body | False | True | untyped in OpenAPI |
| `hospital_email` | body | False | True | untyped in OpenAPI |
| `city` | body | True | False | type=string; minLength=1; maxLength=100 |
| `state` | body | False | True | untyped in OpenAPI |
| `plan` | body | False | True | untyped in OpenAPI |
| `billing_cycle` | body | False | True | untyped in OpenAPI |
| `message` | body | False | True | untyped in OpenAPI |
| `shared` | body | False | False | type=boolean |
| `allow_duplicate` | body | False | False | type=boolean |

## API-0144 GET `/crm/leads/{lead_id}`

Function `read_lead` in `Routers.lead_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `lead_id` | path | True | False | type=integer |

## API-0145 PATCH `/crm/leads/{lead_id}`

Function `edit_lead` in `Routers.lead_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `lead_id` | path | True | False | type=integer |
| `priority` | body | False | True | untyped in OpenAPI |
| `source` | body | False | True | untyped in OpenAPI |
| `hospital_type` | body | False | True | untyped in OpenAPI |
| `contact_person` | body | False | True | untyped in OpenAPI |
| `designation` | body | False | True | untyped in OpenAPI |
| `contact_phone` | body | False | True | untyped in OpenAPI |
| `contact_email` | body | False | True | untyped in OpenAPI |
| `hospital_email` | body | False | True | untyped in OpenAPI |
| `city` | body | False | True | untyped in OpenAPI |
| `state` | body | False | True | untyped in OpenAPI |
| `plan` | body | False | True | untyped in OpenAPI |
| `billing_cycle` | body | False | True | untyped in OpenAPI |

## API-0146 POST `/crm/leads/{lead_id}/agree`

Function `agree` in `Routers.lead_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `lead_id` | path | True | False | type=integer |
| `plan` | body | True | False | type=string |
| `billing_cycle` | body | True | False | type=string |
| `note` | body | False | True | untyped in OpenAPI |
| `hospital_email` | body | False | True | untyped in OpenAPI |

## API-0147 POST `/crm/leads/{lead_id}/claim`

Function `claim` in `Routers.lead_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `lead_id` | path | True | False | type=integer |

## API-0148 POST `/crm/leads/{lead_id}/close`

Function `close` in `Routers.lead_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `lead_id` | path | True | False | type=integer |
| `reason` | body | True | False | type=string |
| `note` | body | False | True | untyped in OpenAPI |

## API-0149 POST `/crm/leads/{lead_id}/contacts`

Function `contact` in `Routers.lead_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `lead_id` | path | True | False | type=integer |
| `method` | body | True | False | type=string |
| `outcome` | body | True | False | type=string |
| `note` | body | True | False | type=string; minLength=1; maxLength=2000 |
| `follow_up_date` | body | False | True | untyped in OpenAPI |
| `next_action` | body | False | True | untyped in OpenAPI |
| `reason` | body | False | True | untyped in OpenAPI |

## API-0150 POST `/crm/leads/{lead_id}/follow-up`

Function `follow_up` in `Routers.lead_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `lead_id` | path | True | False | type=integer |
| `follow_up_date` | body | True | False | type=string; format=date |
| `next_action` | body | False | True | untyped in OpenAPI |
| `note` | body | False | True | untyped in OpenAPI |

## API-0151 POST `/crm/leads/{lead_id}/notes`

Function `note` in `Routers.lead_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `lead_id` | path | True | False | type=integer |
| `note` | body | True | False | type=string; minLength=1; maxLength=2000 |

## API-0152 POST `/crm/leads/{lead_id}/reopen`

Function `reopen` in `Routers.lead_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `lead_id` | path | True | False | type=integer |


# Fields for `Routers.lab_technician_notification_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0134 GET `/lab/notifications`

Function `list_notifications` in `Routers.lab_technician_notification_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `page` | query | False | False | type=integer; minimum=1 |
| `limit` | query | False | False | type=integer; minimum=1; maximum=100 |
| `search` | query | False | True | untyped in OpenAPI |
| `is_read` | query | False | True | untyped in OpenAPI |
| `source_module` | query | False | True | untyped in OpenAPI |
| `notification_type` | query | False | True | untyped in OpenAPI |
| `start_date` | query | False | True | untyped in OpenAPI |
| `end_date` | query | False | True | untyped in OpenAPI |

## API-0135 PATCH `/lab/notifications/read-all`

Function `mark_all_notifications_read` in `Routers.lab_technician_notification_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0136 GET `/lab/notifications/unread-count`

Function `get_unread_count` in `Routers.lab_technician_notification_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0137 PATCH `/lab/notifications/{notification_id}/read`

Function `mark_notification_read` in `Routers.lab_technician_notification_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `notification_id` | path | True | False | type=integer |


# Fields for `Routers.receptionist_notification_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0362 GET `/receptionist/notifications`

Function `list_notifications` in `Routers.receptionist_notification_router`.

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

## API-0363 PATCH `/receptionist/notifications/read-all`

Function `mark_all_notifications_read` in `Routers.receptionist_notification_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0364 GET `/receptionist/notifications/unread-count`

Function `get_unread_count` in `Routers.receptionist_notification_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0365 PATCH `/receptionist/notifications/{notification_id}/read`

Function `mark_notification_read` in `Routers.receptionist_notification_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `notification_id` | path | True | False | type=integer |


# Fields for `Routers.ipd_notification_router`

Constraints below are copied from the generated OpenAPI schema. They are the documented contract, not a runtime pass.

## API-0111 GET `/ipd/notifications`

Function `list_notifications` in `Routers.ipd_notification_router`.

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

## API-0112 PATCH `/ipd/notifications/read-all`

Function `mark_all_notifications_read` in `Routers.ipd_notification_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0113 GET `/ipd/notifications/unread-count`

Function `get_unread_count` in `Routers.ipd_notification_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| none |  |  |  | no request fields in OpenAPI |

## API-0114 PATCH `/ipd/notifications/{notification_id}/read`

Function `mark_notification_read` in `Routers.ipd_notification_router`.

| Field | In | Required | Nullable | Constraints |
|---|---|---|---|---|
| `notification_id` | path | True | False | type=integer |


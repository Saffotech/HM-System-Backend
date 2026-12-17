# Shared validation rules

These rules describe the current request-validation handler in `http_errors.py` (`request_validation_handler`, `_field_from_loc`, `_validation_message`). They are not a claim that every field was executed.

| Rule ID | Current behavior | Source |
|---|---|---|
| VR-422 | Request body, query, path, and header validation failures return HTTP 422, `code` `VALIDATION_ERROR` | `request_validation_handler` |
| VR-ONE | One field error uses that safe message as `detail` | same function |
| VR-MANY | More than one field error uses `detail` `Request validation failed` | same function |
| VR-MISSING | A missing field whose path was resolved to a schema name uses `{Field} is required` | `_validation_message` |
| VR-ALLOW | A custom message is returned only when it is in `_REVIEWED_VALIDATION_MESSAGES` | `_validation_message` |
| VR-FALLBACK | Any other custom message becomes the type fallback, usually `Invalid value` | `_VALIDATION_FALLBACK` |
| VR-SENSITIVE | Fields whose path contains password, otp, aadhaar, aadhar, token, secret, or authorization use a fixed message and do not echo the submitted value | `_sensitive_field_message` |
| VR-DICT | A client-supplied dictionary key is not used as `errors[].field`. The segment is `value` | `_field_from_loc` |
| VR-INDEX | A list index from 0 through 10000 is kept. Other location pieces that are not model fields become `value` | `_field_from_loc` |
| VR-JSON | Malformed JSON uses field `body` and message `Request body is not valid JSON` | `_field_error` |
| VR-NO-500 | `ValueError` and response-model validation are not converted to HTTP 422. Response validation stays HTTP 500 | handler registration |

Field-level constraints such as `minLength`, `enum`, and `format` are whatever that operation's Pydantic model declares. They are listed per field in `modules/`. A blank constraint cell means OpenAPI did not declare that constraint. That is not, by itself, a defect.

Create versus update differences are not compared in this pass.

# API error format (#4)

Every error from our API has the same shape, so the Vue app can handle all of them in one place
(`toFormErrors` in `frontend/src/utils/errors.js`).

```json
{ "error": { "code": "room_unavailable", "message": "That room was just booked." } }
```

- `code`: stable and snake_case. The client branches on it, so don't rename one once it's used.
- `message`: plain English a guest can read. Never a stack trace, SQL or other server internals.
- `fields`: only on `validation_error`. One list of messages per field. Nested fields use dotted
  names, and items in a list are numbered:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Please check the highlighted fields.",
    "fields": {
      "phone": ["Enter a valid phone number."],
      "preferences.bed_type": ["\"waterbed\" is not a valid choice."]
    }
  }
}
```

If a serializer's `validate()` raises a message that isn't about one field, it becomes `message`.

## Codes every endpoint can return

| Code | HTTP | When | Message |
|---|---|---|---|
| `validation_error` | 400 | A serializer or `ValidationError` rejected the input. | The form-wide message, or "Please check the highlighted fields." |
| `parse_error` | 400 | The body isn't valid JSON. | "We couldn't read that request. Please try again." |
| `not_authenticated` | **401** | Signed out, or the session ended. | "Please sign in to continue." |
| `permission_denied` | 403 | Signed in without the role or ownership. | "You don't have permission to do that." unless the view gave its own |
| `csrf_failed` | 403 | The CSRF token is missing or stale. | "Your page is out of date. Refresh it and try again." |
| `not_found` | 404 | Unknown id or unknown `/api/` URL. | "We couldn't find that." |
| `method_not_allowed` | 405 | Wrong HTTP method. The `Allow` header lists the right ones. | DRF's message |
| `throttled` | 429 | Too many requests. The `Retry-After` header says how long to wait. | "Too many requests. Please wait a moment and try again." |
| `server_error` | 500 | A bug. Django logs the traceback; the response reveals nothing. | "Something went wrong on our side. Please try again." |

**Why 401 and not 403 for a signed-out request:** DRF answers 403 for both "signed out" and "not
allowed" when it uses session cookies. The app needs to tell them apart: 401 means "send them to
sign in and bring them back", 403 means "show them they can't do this".

## Feature codes

Each feature documents its own codes in its API contract. Known so far:

| Code | HTTP | Contract |
|---|---|---|
| `room_unavailable` | 409 | `docs/booking-api.md`, `docs/after-booking-api.md` |
| `capacity_exceeded` | 400 | `docs/booking-api.md`, `docs/after-booking-api.md` |
| `hold_expired` | 409 | RFP A.6.3 |
| `cancellation_not_allowed` | 409 | `docs/after-booking-api.md` |
| `modification_not_allowed` | 409 | `docs/after-booking-api.md` |
| `upgrade_pending` | 409 | `docs/after-booking-api.md` |
| `payment_failed` | 402 | RFP A.6.3 |
| `idempotency_conflict` | 409 | RFP A.6.3 |

## Raising an error from a view or service

For a rule the client handles specially, raise `ApiError` with a code, a message and a status:

```python
from rest_framework import status

from apps.core.exceptions import ApiError

raise ApiError("room_unavailable", "That room was just booked for your dates.", status.HTTP_409_CONFLICT)
```

For input problems, raise DRF's `ValidationError` (or let a serializer do it). For "not yours",
raise `NotFound` rather than `PermissionDenied`, so ids can't be probed. Don't build error
responses by hand: the handler in `apps/core/exceptions.py` does it.

## What isn't in this shape

- **django-allauth's sign-in endpoints** (`/api/auth/...`) keep allauth's own shape,
  `{"status": 400, "errors": [{"code", "param", "message"}]}`. The frontend reads both. A CSRF
  failure on them does use our shape (`csrf_failed`).
- **The Django admin** (`/admin/`) keeps Django's normal HTML error pages.
- **With `DEBUG=True`**, a crash or an unknown URL shows Django's debug page instead of JSON, so
  the traceback is visible during development.

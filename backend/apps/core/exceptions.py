"""One error shape for every API response (issue #4).

Every error the API returns looks like this::

    {"error": {"code": "room_unavailable", "message": "That room was just booked."}}

Validation errors add ``fields``, with one list of messages per field. Nested
fields use dotted names, such as ``preferences.bed_type``::

    {"error": {"code": "validation_error", "message": "Please check the highlighted fields.",
               "fields": {"phone": ["Enter a valid phone number."]}}}

``code`` is stable and meant for the client to branch on. ``message`` is plain
English a guest can read; it never holds a stack trace or raw server output.
The codes and how to add one are in ``docs/api-errors.md``.

django-allauth's sign-in endpoints keep their own shape (``{"status", "errors"}``),
which the frontend also reads.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.settings import api_settings
from rest_framework.views import exception_handler

VALIDATION_ERROR = "validation_error"
CSRF_FAILED = "csrf_failed"

#: Messages used in place of DRF's defaults, which are written for developers.
FRIENDLY_MESSAGES = {
    "not_authenticated": "Please sign in to continue.",
    "authentication_failed": "Please sign in to continue.",
    "permission_denied": "You don't have permission to do that.",
    "not_found": "We couldn't find that.",
    "parse_error": "We couldn't read that request. Please try again.",
    "throttled": "Too many requests. Please wait a moment and try again.",
    VALIDATION_ERROR: "Please check the highlighted fields.",
    CSRF_FAILED: "Your page is out of date. Refresh it and try again.",
}


class ApiError(exceptions.APIException):
    """An error with its own code, for a rule the client handles specially.

    Example::

        raise ApiError("room_unavailable", "That room was just booked.", status.HTTP_409_CONFLICT)
    """

    def __init__(self, code: str, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        """Create the error.

        Args:
            code: Stable, snake_case code the client can branch on.
            message: What to tell the guest.
            status_code: HTTP status to answer with.

        """
        self.status_code = status_code
        super().__init__(detail=message, code=code)


def error_body(code: str, message: str, fields: dict[str, list[str]] | None = None) -> dict:
    """Build the error body.

    Args:
        code: Stable error code.
        message: What to tell the guest.
        fields: Messages per field, for validation errors.

    Returns:
        ``{"error": {...}}``, with ``fields`` only when there are any.

    """
    error: dict[str, Any] = {"code": code, "message": message}
    if fields:
        error["fields"] = fields
    return {"error": error}


def api_exception_handler(exc: Exception, context: dict) -> Response | None:
    """DRF ``EXCEPTION_HANDLER``: answer every API error in the one shape.

    DRF's own handler first turns Django's ``Http404`` and ``PermissionDenied``
    into API errors and sets headers such as ``Allow`` and ``Retry-After``,
    which are kept. A request without a valid session answers 401, not DRF's
    default 403, so the client can tell "sign in again" from "not allowed".

    Anything else, such as a bug, is left to Django, so it is logged and
    answered by ``apps.core.views.server_error``.

    Args:
        exc: The exception a view raised.
        context: DRF's context, with the view and request.

    Returns:
        The error response, or ``None`` for exceptions DRF doesn't handle.

    """
    # Convert Django's exceptions here, as DRF would, so the code below sees the
    # DRF exception (with its code) and not the Django one, whose text is internal.
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, exceptions.ValidationError):
        fields, general = _flatten(exc.detail)
        message = " ".join(general) or FRIENDLY_MESSAGES[VALIDATION_ERROR]
        response.data = error_body(VALIDATION_ERROR, message, fields)
        return response

    if isinstance(exc, exceptions.NotAuthenticated | exceptions.AuthenticationFailed):
        response.status_code = status.HTTP_401_UNAUTHORIZED

    code = _code(exc)
    message = str(exc.detail)
    if code in FRIENDLY_MESSAGES and _is_default_message(exc):
        message = FRIENDLY_MESSAGES[code]
    response.data = error_body(code, message)
    return response


def _code(exc: Exception) -> str:
    """Read the error code: the one given when raised, else the exception's default."""
    detail = getattr(exc, "detail", None)
    if isinstance(exc, exceptions.PermissionDenied) and str(detail).startswith("CSRF Failed"):
        return CSRF_FAILED
    code = getattr(detail, "code", None) or getattr(exc, "default_code", None)
    return str(code or "error")


def _is_default_message(exc: Exception) -> bool:
    """Whether the exception carries DRF's default text rather than one written for it."""
    detail = str(getattr(exc, "detail", ""))
    if isinstance(exc, exceptions.PermissionDenied) and detail.startswith("CSRF Failed"):
        return True
    if isinstance(exc, exceptions.Throttled):
        return True  # DRF adds the wait to its text; the Retry-After header has it too.
    if isinstance(exc, exceptions.ParseError):
        return True  # DRF's text quotes the parser's internals.
    return detail == str(getattr(exc, "default_detail", ""))


def _flatten(detail: Any, prefix: str = "") -> tuple[dict[str, list[str]], list[str]]:
    """Turn DRF's nested validation detail into dotted field names and general messages.

    ``{"preferences": {"bed_type": ["Bad."]}}`` becomes ``{"preferences.bed_type": ["Bad."]}``;
    items of a list of objects are numbered, as in ``guests.0.name``. ``non_field_errors``
    and bare messages are general.
    """
    fields: dict[str, list[str]] = {}
    general: list[str] = []

    def add(name: str, message: str) -> None:
        if name:
            fields.setdefault(name, []).append(message)
        else:
            general.append(message)

    def walk(value: Any, name: str) -> None:
        if isinstance(value, Mapping):
            for key, inner in value.items():
                is_general = key == api_settings.NON_FIELD_ERRORS_KEY
                walk(inner, name if is_general else _join(name, str(key)))
        elif isinstance(value, Sequence) and not isinstance(value, str):
            for index, item in enumerate(value):
                nested = isinstance(item, Mapping | list)
                walk(item, _join(name, str(index)) if nested else name)
        else:
            add(name, str(value))

    walk(detail, prefix)
    return fields, general


def _join(prefix: str, name: str) -> str:
    return f"{prefix}.{name}" if prefix else name

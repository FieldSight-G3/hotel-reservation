"""Views for the core app: the health check, and errors Django answers itself.

DRF views report errors through ``apps.core.exceptions.api_exception_handler``.
A few errors never reach DRF: an unknown ``/api/`` URL, a crash, and a failed
CSRF check on a plain Django view such as django-allauth's. The handlers below
answer those in the same JSON shape under ``/api/``, and as Django's usual
pages everywhere else (the Django admin).
"""

from django.db import connection
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views import csrf, defaults
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.exceptions import CSRF_FAILED, FRIENDLY_MESSAGES, error_body


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request: Request) -> Response:
    """Report that the API is up and can reach the database.

    Used by the load balancer health check and by the frontend smoke test.

    Args:
        request: The incoming request.

    Returns:
        ``{"status": "ok"}`` when the database answers a trivial query.

    """
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return Response({"status": "ok"})


def _is_api(request: HttpRequest) -> bool:
    return request.path.startswith("/api/")


def not_found(request: HttpRequest, exception: Exception) -> HttpResponse:
    """``handler404``: JSON for an unknown ``/api/`` URL. Used only when ``DEBUG`` is off."""
    if _is_api(request):
        body = error_body("not_found", FRIENDLY_MESSAGES["not_found"])
        return JsonResponse(body, status=404)
    return defaults.page_not_found(request, exception)


def server_error(request: HttpRequest) -> HttpResponse:
    """``handler500``: JSON for a crash under ``/api/``, without any detail of what broke.

    Django has already logged the exception. Used only when ``DEBUG`` is off; in
    development the debug page shows the traceback instead.
    """
    if _is_api(request):
        body = error_body("server_error", "Something went wrong on our side. Please try again.")
        return JsonResponse(body, status=500)
    return defaults.server_error(request)


def csrf_failure(request: HttpRequest, reason: str = "") -> HttpResponse:
    """``CSRF_FAILURE_VIEW``: JSON when a plain Django view under ``/api/`` fails its CSRF check."""
    if _is_api(request):
        return JsonResponse(error_body(CSRF_FAILED, FRIENDLY_MESSAGES[CSRF_FAILED]), status=403)
    return csrf.csrf_failure(request, reason=reason)

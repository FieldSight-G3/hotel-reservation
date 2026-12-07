"""Views for the core app."""

from django.db import connection
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response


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

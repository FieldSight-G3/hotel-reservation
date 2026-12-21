"""Payment endpoints."""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsGuest
from apps.accounts.roles import Role, has_role
from apps.reservations.models import Reservation

from .exceptions import PaymentError
from .serializers import CreateIntentSerializer, PaymentStartSerializer
from .services import create_payment_intent


def error_response(code: str, message: str, status: int) -> Response:
    """Build the team's error body: ``{"error": {"code": ..., "message": ...}}``."""
    return Response({"error": {"code": code, "message": message}}, status=status)


class CreateIntentView(APIView):
    """Start or continue paying for a held reservation.

    Guests can pay for their own reservations and Admins for any. Someone else's reservation
    returns 404, so IDs can't be probed.
    """

    permission_classes = [IsGuest]

    @extend_schema(request=CreateIntentSerializer, responses=PaymentStartSerializer)
    def post(self, request: Request) -> Response:
        """Return the client secret for the reservation's Payment Intent."""
        body = CreateIntentSerializer(data=request.data)
        if not body.is_valid():
            return error_response("validation_error", "Choose a reservation to pay for.", 400)
        reservations = Reservation.objects.select_related("guest")
        if not has_role(request.user, Role.ADMIN):
            reservations = reservations.filter(guest=request.user)
        reservation = reservations.filter(pk=body.validated_data["reservation_id"]).first()
        if reservation is None:
            return error_response("not_found", "We couldn't find that reservation.", 404)
        try:
            start = create_payment_intent(reservation)
        except PaymentError as error:
            return error_response(error.code, str(error), error.status_code)
        return Response(PaymentStartSerializer(start).data)

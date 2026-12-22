"""Payment endpoints. Errors use the team's shape, from ``apps.core.exceptions``."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsGuest
from apps.accounts.roles import Role, has_role
from apps.core.exceptions import ApiError
from apps.reservations.models import Reservation

from .exceptions import PaymentError
from .serializers import CreateIntentSerializer, PaymentStartSerializer
from .services import create_payment_intent
from .webhooks import handle_event, verify_event


@contextmanager
def payment_errors() -> Iterator[None]:
    """Answer a ``PaymentError`` with its own code, status and message."""
    try:
        yield
    except PaymentError as error:
        raise ApiError(error.code, str(error), error.status_code) from error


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
        body.is_valid(raise_exception=True)
        reservations = Reservation.objects.select_related("guest")
        if not has_role(request.user, Role.ADMIN):
            reservations = reservations.filter(guest=request.user)
        reservation = reservations.filter(pk=body.validated_data["reservation_id"]).first()
        if reservation is None:
            raise NotFound("We couldn't find that reservation.")
        with payment_errors():
            start = create_payment_intent(reservation)
        return Response(PaymentStartSerializer(start).data)


class StripeWebhookView(APIView):
    """``POST /api/webhooks/stripe/``: Stripe reports payments that succeeded or failed.

    Stripe can't sign in, so the signature check in :func:`verify_event` is the only access
    control. There are no cookies, so no CSRF check either. Any answer but 2xx makes Stripe send
    the event again later.
    """

    authentication_classes: list = []
    permission_classes = [AllowAny]

    @extend_schema(exclude=True)
    def post(self, request: Request) -> Response:
        """Verify and handle one event."""
        with payment_errors():
            event = verify_event(request.body, request.headers.get("Stripe-Signature", ""))
            handle_event(event)
        return Response({"received": True})

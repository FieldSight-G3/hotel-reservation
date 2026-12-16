"""The signed-in guest's own reservations, for the My reservations and Cancel pages."""

from datetime import datetime
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone
from rest_framework import generics
from rest_framework.exceptions import APIException, ErrorDetail, NotFound
from rest_framework.response import Response

from apps.accounts.permissions import IsGuest, IsOwnerOrAdmin
from apps.accounts.roles import Role, has_role
from apps.cancellations.policy import CancellationNotAllowed, refund_for_cancellation
from apps.reservations.models import Reservation
from apps.reservations.serializers import ReservationSerializer, amount_paid


def current_time() -> datetime:
    """Return now. Tests replace this to pin the moment the policies are checked against."""
    return timezone.now()


class BadRequest(APIException):
    """A 400 for a request the API can't answer, such as an unknown ``when``."""

    status_code = 400
    default_code = "validation_error"


class CancellationConflict(APIException):
    """A 409 for a reservation the cancellation policy no longer lets the guest cancel."""

    status_code = 409
    default_code = "cancellation_not_allowed"


def issue_refund(reservation: Reservation, amount: Decimal) -> None:
    """Refund the guest's payment; does nothing until payments (#7) connects it to Stripe."""


class ErrorShapeMixin:
    """Return errors as ``{"error": {"code", "message"}}``, the shape the frontend reads."""

    def handle_exception(self, exc: Exception) -> Response:
        """Let DRF build the error response, then reshape its ``detail``."""
        response = super().handle_exception(exc)
        detail = response.data.get("detail") if isinstance(response.data, dict) else None
        if isinstance(detail, ErrorDetail):
            response.data = {"error": {"code": detail.code, "message": str(detail)}}
        return response


class MyReservationsMixin(ErrorShapeMixin):
    """Shared setup: guests only, their own reservations, policies checked at one moment."""

    serializer_class = ReservationSerializer
    permission_classes = [IsGuest]

    def initial(self, request, *args, **kwargs) -> None:
        """Pin the moment for this request so every reservation is judged at the same time."""
        self.now = current_time()
        super().initial(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[Reservation]:
        """Return the signed-in user's reservations with their rooms and room types."""
        return Reservation.objects.filter(guest=self.request.user).select_related("room__room_type")

    def get_serializer_context(self) -> dict:
        """Add the request's moment for the cancel and change policies."""
        return {**super().get_serializer_context(), "now": self.now}


class MyReservationList(MyReservationsMixin, generics.ListAPIView):
    """List the guest's upcoming (soonest first) or past (most recent first) reservations."""

    def get_queryset(self) -> QuerySet[Reservation]:
        """Split by ``?when=``: upcoming is active and not checked out yet, past is the rest."""
        when = self.request.query_params.get("when")
        today = timezone.localtime(self.now, timezone.get_default_timezone()).date()
        upcoming = Q(check_out__gte=today, status__in=Reservation.ACTIVE_STATUSES)
        reservations = super().get_queryset()
        if when == "upcoming":
            return reservations.filter(upcoming).order_by("check_in", "id")
        if when == "past":
            return reservations.exclude(upcoming).order_by("-check_in", "-id")
        raise BadRequest("Ask for when=upcoming or when=past.")


class MyReservationDetail(MyReservationsMixin, generics.RetrieveAPIView):
    """One of the guest's reservations. Anyone else's is a 404, so ids can't be probed."""

    def get_object(self) -> Reservation:
        """Return the reservation if it's the guest's own."""
        try:
            return self.get_queryset().get(pk=self.kwargs["pk"])
        except Reservation.DoesNotExist:
            raise NotFound("We couldn't find that reservation.") from None


class CancelReservation(ErrorShapeMixin, generics.GenericAPIView):
    """Cancel a reservation, refund what the policy allows and release its pending upgrade."""

    permission_classes = [IsOwnerOrAdmin.using("guest")]

    def get_queryset(self) -> QuerySet[Reservation]:
        """Return every reservation for an Admin, otherwise only the user's own."""
        reservations = Reservation.objects.select_related("room__room_type")
        if has_role(self.request.user, Role.ADMIN):
            return reservations
        return reservations.filter(guest=self.request.user)

    def post(self, request, pk: int) -> Response:
        """Refund, cancel and release the hold in one transaction, with the reservation locked."""
        now = current_time()
        with transaction.atomic():
            try:
                reservation = self.get_queryset().select_for_update(of=("self",)).get(pk=pk)
            except Reservation.DoesNotExist:
                raise NotFound("We couldn't find that reservation.") from None
            self.check_object_permissions(request, reservation)
            try:
                refund = refund_for_cancellation(
                    reservation.status,
                    amount_paid(reservation),
                    reservation.check_in,
                    reservation.refund_deadline,
                    now,
                )
            except CancellationNotAllowed as error:
                raise CancellationConflict(str(error)) from None
            if refund > 0:
                issue_refund(reservation, refund)
            reservation.status = Reservation.Status.CANCELLED
            reservation.save(update_fields=["status", "updated_at"])
            reservation.upgrades.filter(status=Reservation.Status.HELD).update(
                status=Reservation.Status.CANCELLED
            )
        body = ReservationSerializer(reservation, context={"now": now}).data
        return Response({**body, "refund": f"{refund:.2f}"})

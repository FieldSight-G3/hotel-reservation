"""The signed-in guest's own reservations, for the My reservations, Cancel and Change pages."""

from datetime import date, datetime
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
from apps.catalog.models import RoomType
from apps.catalog.pricing import stay_price
from apps.modifications.policy import (
    InvalidStay,
    ModificationNotAllowed,
    ensure_modifiable,
    price_difference,
    validate_stay,
)
from apps.reservations.availability import free_rooms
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


class ModificationConflict(APIException):
    """A 409 for a reservation the modification policy no longer lets the guest change."""

    status_code = 409
    default_code = "modification_not_allowed"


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


class OwnOrAdminReservationMixin(ErrorShapeMixin):
    """Shared setup: the guest acts on their own reservations, an Admin on anyone's."""

    permission_classes = [IsOwnerOrAdmin.using("guest")]

    def get_queryset(self) -> QuerySet[Reservation]:
        """Return every reservation for an Admin, otherwise only the user's own."""
        reservations = Reservation.objects.select_related("room__room_type")
        if has_role(self.request.user, Role.ADMIN):
            return reservations
        return reservations.filter(guest=self.request.user)


class CancelReservation(OwnOrAdminReservationMixin, generics.GenericAPIView):
    """Cancel a reservation, refund what the policy allows and release its pending upgrade."""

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


def requested_stay(params: dict) -> tuple[date, date, int]:
    """Read ``check_in``, ``check_out`` and ``guests`` from the query string."""
    try:
        check_in = date.fromisoformat(params["check_in"])
        check_out = date.fromisoformat(params["check_out"])
        guests = int(params["guests"])
    except (KeyError, ValueError):
        raise BadRequest(
            "Send check_in and check_out as YYYY-MM-DD and guests as a whole number."
        ) from None
    return check_in, check_out, guests


def unavailable_option(room_type: RoomType) -> dict:
    """Return a room type the guest can't change to, with no price."""
    return {
        "room_type_id": room_type.id,
        "room_type_name": room_type.name,
        "max_guests": room_type.max_guests,
        "available": False,
        "new_total": None,
        "difference": None,
    }


def change_option(
    reservation: Reservation,
    room_type: RoomType,
    check_in: date,
    check_out: date,
    guests: int,
    now: datetime,
) -> dict:
    """Return whether the reservation can change to this room type and stay, and what it costs.

    A costlier change is held as a new reservation that can't overlap the current one, so the
    current stay keeps blocking its own room; otherwise it doesn't block it.
    """
    if guests > room_type.max_guests:
        return unavailable_option(room_type)
    new_total = stay_price(room_type, check_in, check_out)
    difference = price_difference(
        amount_paid(reservation), new_total, reservation.refund_deadline, now
    )
    ignoring = None if difference > 0 else reservation
    if not free_rooms(room_type, check_in, check_out, ignoring=ignoring).exists():
        return unavailable_option(room_type)
    return {
        **unavailable_option(room_type),
        "available": True,
        "new_total": f"{new_total:.2f}",
        "difference": f"{difference:.2f}",
    }


class ModifyOptions(OwnOrAdminReservationMixin, generics.GenericAPIView):
    """Every room type the reservation could change to for a new stay, with its price."""

    def get(self, request, pk: int) -> Response:
        """Check the reservation can change and the stay is valid, then list the options."""
        now = current_time()
        reservation = self.get_reservation(pk)
        try:
            ensure_modifiable(reservation.status, reservation.check_in, now)
        except ModificationNotAllowed as error:
            raise ModificationConflict(str(error)) from None
        check_in, check_out, guests = requested_stay(request.query_params)
        today = timezone.localtime(now, timezone.get_default_timezone()).date()
        try:
            # Capacity is checked per room type below, so it isn't an error here.
            validate_stay(check_in, check_out, guests, capacity=guests, today=today)
        except InvalidStay as error:
            raise BadRequest(str(error)) from None
        options = [
            change_option(reservation, room_type, check_in, check_out, guests, now)
            for room_type in RoomType.objects.all()
        ]
        return Response(options)

    def get_reservation(self, pk: int) -> Reservation:
        """Return the reservation if this user may see it, otherwise a 404."""
        try:
            reservation = self.get_queryset().get(pk=pk)
        except Reservation.DoesNotExist:
            raise NotFound("We couldn't find that reservation.") from None
        self.check_object_permissions(self.request, reservation)
        return reservation

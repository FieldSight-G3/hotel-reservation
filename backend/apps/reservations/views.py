"""The signed-in guest's own reservations, for the My reservations, Cancel and Change pages."""

from datetime import date, datetime

from django.db.models import Q, QuerySet
from django.utils import timezone
from rest_framework import generics
from rest_framework.exceptions import APIException, NotFound
from rest_framework.response import Response

from apps.accounts.permissions import IsGuest, IsOwnerOrAdmin
from apps.accounts.roles import Role, has_role
from apps.cancellations.policy import CancellationNotAllowed
from apps.cancellations.services import cancel_reservation, refunds_if_cancelled, started_cancels
from apps.catalog.models import RoomType
from apps.core.exceptions import ApiError
from apps.modifications.policy import InvalidStay, ModificationNotAllowed
from apps.modifications.services import (
    CapacityExceeded,
    ChangeQuote,
    ChangeResult,
    RoomUnavailable,
    UpgradePending,
    change_reservation,
    ensure_can_change,
    quote_change,
    release_expired_upgrades,
    validate_new_stay,
)
from apps.payments.exceptions import PaymentError
from apps.reservations.models import Reservation
from apps.reservations.serializers import ReservationSerializer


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


class MyReservationsMixin:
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

    def list(self, request, *args, **kwargs) -> Response:
        """Return the reservations, looking up all their refunds and cancels together."""
        reservations = list(self.get_queryset())
        context = {
            **self.get_serializer_context(),
            "refunds": refunds_if_cancelled(reservations, self.now),
            "started_cancels": started_cancels(reservations),
        }
        return Response(ReservationSerializer(reservations, many=True, context=context).data)


class MyReservationDetail(MyReservationsMixin, generics.RetrieveAPIView):
    """One of the guest's reservations. Anyone else's is a 404, so ids can't be probed."""

    def get_object(self) -> Reservation:
        """Return the reservation if it's the guest's own."""
        try:
            return self.get_queryset().get(pk=self.kwargs["pk"])
        except Reservation.DoesNotExist:
            raise NotFound("We couldn't find that reservation.") from None


class OwnOrAdminReservationMixin:
    """Shared setup: the guest acts on their own reservations, an Admin on anyone's."""

    permission_classes = [IsOwnerOrAdmin.using("guest")]

    def get_queryset(self) -> QuerySet[Reservation]:
        """Return every reservation for an Admin, otherwise only the user's own."""
        reservations = Reservation.objects.select_related("room__room_type")
        if has_role(self.request.user, Role.ADMIN):
            return reservations
        return reservations.filter(guest=self.request.user)

    def get_reservation(self, pk: int) -> Reservation:
        """Return the reservation if this user may act on it, otherwise a 404."""
        try:
            reservation = self.get_queryset().get(pk=pk)
        except Reservation.DoesNotExist:
            raise NotFound("We couldn't find that reservation.") from None
        self.check_object_permissions(self.request, reservation)
        return reservation


class CancelReservation(OwnOrAdminReservationMixin, generics.GenericAPIView):
    """Cancel a reservation, refund what the policy allows and release its pending upgrade."""

    def post(self, request, pk: int) -> Response:
        """Refund, release any held upgrade and cancel."""
        now = current_time()
        try:
            reservation, refund = cancel_reservation(self.get_reservation(pk), request.user, now)
        except CancellationNotAllowed as error:
            raise CancellationConflict(str(error)) from None
        except PaymentError as error:
            raise ApiError(error.code, str(error), error.status_code) from None
        body = ReservationSerializer(reservation, context={"now": now}).data
        return Response({**body, "refund": f"{refund:.2f}"})


def requested_stay(params: dict) -> tuple[date, date, int]:
    """Read ``check_in``, ``check_out`` and ``guests`` from the query string."""
    try:
        check_in = date.fromisoformat(params["check_in"])
        check_out = date.fromisoformat(params["check_out"])
        guests = int(params["guests"])
    except (KeyError, TypeError, ValueError):
        raise BadRequest(
            "Send check_in and check_out as YYYY-MM-DD and guests as a whole number."
        ) from None
    return check_in, check_out, guests


def change_option(room_type: RoomType, quote: ChangeQuote | None) -> dict:
    """Return a room type as a change option, priced if the guest can change to it."""
    return {
        "room_type_id": room_type.id,
        "room_type_name": room_type.name,
        "max_guests": room_type.max_guests,
        "available": quote is not None,
        "new_total": None if quote is None else f"{quote.new_total:.2f}",
        "difference": None if quote is None else f"{quote.difference:.2f}",
    }


class ModifyOptions(OwnOrAdminReservationMixin, generics.GenericAPIView):
    """Every room type the reservation could change to for a new stay, with its price."""

    def get(self, request, pk: int) -> Response:
        """Check the reservation can change and the stay is valid, then list the options."""
        now = current_time()
        release_expired_upgrades(now)
        reservation = self.get_reservation(pk)
        try:
            ensure_can_change(reservation, now)
        except ModificationNotAllowed as error:
            raise ModificationConflict(str(error)) from None
        check_in, check_out, guests = requested_stay(request.query_params)
        try:
            validate_new_stay(check_in, check_out, guests, now)
        except InvalidStay as error:
            raise BadRequest(str(error)) from None
        options = [
            change_option(
                room_type, quote_change(reservation, room_type, check_in, check_out, guests, now)
            )
            for room_type in RoomType.objects.all()
        ]
        return Response(options)


def upgrade_body(result: ChangeResult) -> dict:
    """Return what the Change page needs to take the payment for a held upgrade."""
    return {
        "id": result.upgrade.id,
        "amount_due": f"{result.payment.payment.amount:.2f}",
        "hold_expires_at": result.upgrade.hold_expires_at.isoformat(),
        "client_secret": result.payment.client_secret,
    }


class ChangeReservation(OwnOrAdminReservationMixin, generics.GenericAPIView):
    """Confirm a change chosen from modify-options, or hold a dearer one for payment."""

    def patch(self, request, pk: int) -> Response:
        """Check the change again and make it, or hold it and start the payment."""
        now = current_time()
        check_in, check_out, guests = requested_stay(request.data)
        reservation = self.get_reservation(pk)
        room_type = RoomType.objects.filter(pk=request.data.get("room_type_id")).first()
        if room_type is None:
            raise BadRequest("Choose one of the room types on offer.")
        try:
            result = change_reservation(reservation, room_type, check_in, check_out, guests, now)
        except ModificationNotAllowed as error:
            raise ModificationConflict(str(error)) from None
        except InvalidStay as error:
            raise BadRequest(str(error)) from None
        except CapacityExceeded as error:
            raise ApiError("capacity_exceeded", str(error)) from None
        except RoomUnavailable as error:
            raise ApiError("room_unavailable", str(error), 409) from None
        except UpgradePending as error:
            raise ApiError("upgrade_pending", str(error), 409) from None
        except PaymentError as error:
            raise ApiError(error.code, str(error), error.status_code) from None
        if result.upgrade is not None:
            body = {"result": "payment_required", "upgrade": upgrade_body(result)}
            return Response(body, status=201)
        body = ReservationSerializer(result.reservation, context={"now": now}).data
        return Response(
            {
                "result": "changed",
                "reservation": body,
                "refund": f"{result.refund:.2f}",
                "refund_pending": result.refund_pending,
            }
        )

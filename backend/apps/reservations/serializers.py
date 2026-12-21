"""The reservation object the guest's My reservations and Change pages read."""

from datetime import datetime
from decimal import Decimal

from rest_framework import serializers

from apps.cancellations.policy import CancellationNotAllowed, refund_for_cancellation
from apps.modifications.policy import ModificationNotAllowed, ensure_modifiable
from apps.reservations.models import Reservation


def amount_paid(reservation: Reservation) -> Decimal:
    """Return what the guest has paid so far; will come from the payment records once #7 lands."""
    if reservation.status == Reservation.Status.HELD:
        return Decimal("0.00")
    return reservation.total_price


def cancellation_refund(reservation: Reservation, now: datetime) -> Decimal | None:
    """Return what cancelling now would refund, or ``None`` if it can't be cancelled."""
    try:
        return refund_for_cancellation(
            reservation.status,
            amount_paid(reservation),
            reservation.check_in,
            reservation.refund_deadline,
            now,
        )
    except CancellationNotAllowed:
        return None


class ReservationSerializer(serializers.ModelSerializer):
    """A reservation with what the guest may still do with it, as of ``context["now"]``."""

    room_type_id = serializers.IntegerField(source="room.room_type_id", read_only=True)
    room_type_name = serializers.CharField(source="room.room_type.name", read_only=True)
    room_number = serializers.CharField(source="room.number", read_only=True)
    can_cancel = serializers.SerializerMethodField()
    refund_if_cancelled = serializers.SerializerMethodField()
    can_modify = serializers.SerializerMethodField()

    class Meta:
        model = Reservation
        fields = [
            "id",
            "room_type_id",
            "room_type_name",
            "room_number",
            "check_in",
            "check_out",
            "num_guests",
            "total_price",
            "status",
            "refund_deadline",
            "hold_expires_at",
            "can_cancel",
            "refund_if_cancelled",
            "can_modify",
        ]
        read_only_fields = fields

    def get_can_cancel(self, reservation: Reservation) -> bool:
        """Tell whether the cancellation policy still allows cancelling."""
        return cancellation_refund(reservation, self.context["now"]) is not None

    def get_refund_if_cancelled(self, reservation: Reservation) -> str:
        """Return the refund for cancelling now as money, or ``"0.00"`` if it can't be cancelled."""
        refund = cancellation_refund(reservation, self.context["now"]) or Decimal("0")
        return f"{refund:.2f}"

    def get_can_modify(self, reservation: Reservation) -> bool:
        """Tell whether the modification policy still allows changes."""
        try:
            ensure_modifiable(reservation.status, reservation.check_in, self.context["now"])
        except ModificationNotAllowed:
            return False
        return True

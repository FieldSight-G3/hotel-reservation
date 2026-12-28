"""The reservation object the guest's My reservations and Change pages read."""

from rest_framework import serializers

from apps.cancellations.policy import CancellationNotAllowed, ensure_cancellable
from apps.cancellations.services import refunds_if_cancelled
from apps.modifications.policy import ModificationNotAllowed
from apps.modifications.services import ensure_can_change
from apps.reservations.models import Reservation


class ReservationSerializer(serializers.ModelSerializer):
    """A reservation with what the guest may still do with it, as of ``context["now"]``.

    A list passes ``context["refunds"]`` and ``context["started_cancels"]`` so they aren't looked
    up for each reservation.
    """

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
        try:
            ensure_cancellable(reservation.status, reservation.check_in, self.context["now"])
        except CancellationNotAllowed:
            return False
        return True

    def get_refund_if_cancelled(self, reservation: Reservation) -> str:
        """Return the refund for cancelling now as money, or ``"0.00"`` if it can't be cancelled."""
        refunds = self.context.get("refunds")
        if refunds is None:
            refunds = refunds_if_cancelled([reservation], self.context["now"])
        return f"{refunds[reservation.pk]:.2f}"

    def get_can_modify(self, reservation: Reservation) -> bool:
        """Tell whether the guest can still change the stay."""
        try:
            ensure_can_change(reservation, self.context["now"], self.context.get("started_cancels"))
        except ModificationNotAllowed:
            return False
        return True

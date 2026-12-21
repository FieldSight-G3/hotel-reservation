"""Serializers for the booking API (``docs/booking-api.md``)."""

from rest_framework import serializers

from apps.catalog.models import RoomType
from apps.reservations.hotel_time import hotel_today
from apps.reservations.models import Reservation


class StaySerializer(serializers.Serializer):
    """A requested stay. The rules match ``validate_stay`` in ``modifications.policy``."""

    check_in = serializers.DateField()
    check_out = serializers.DateField()
    guests = serializers.IntegerField(min_value=1, max_value=32767)

    def validate_check_in(self, value):
        """Reject a check-in before today at the hotel."""
        if value < hotel_today():
            raise serializers.ValidationError("Check-in can't be in the past.")
        return value

    def validate(self, attrs):
        """Reject a check-out on or before check-in."""
        if attrs["check_out"] <= attrs["check_in"]:
            raise serializers.ValidationError({"check_out": "Check-out must be after check-in."})
        return attrs


class HoldRequestSerializer(StaySerializer):
    """``POST /api/reservations/``: a stay and the room type to hold. No price, no room number."""

    room_type_id = serializers.PrimaryKeyRelatedField(
        queryset=RoomType.objects.all(),
        error_messages={"does_not_exist": "That room type doesn't exist."},
    )


class HoldSerializer(serializers.ModelSerializer):
    """A new hold, in the reservation shape of ``docs/after-booking-api.md``.

    The cancel and change flags come from that API's serializer; a new hold has nothing paid
    to refund and can't be changed, only paid for or released.
    """

    room_type_id = serializers.IntegerField(source="room.room_type_id", read_only=True)
    room_type_name = serializers.CharField(source="room.room_type.name", read_only=True)
    room_number = serializers.CharField(source="room.number", read_only=True)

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
            "hold_expires_at",
            "refund_deadline",
        ]
        read_only_fields = fields


class RoomTypeOptionSerializer(serializers.Serializer):
    """One room type for a stay: what it is, whether it's free, and the stay's total."""

    room_type_id = serializers.IntegerField(source="room_type.id")
    room_type_name = serializers.CharField(source="room_type.name")
    description = serializers.CharField(source="room_type.description")
    max_guests = serializers.IntegerField(source="room_type.max_guests")
    nightly_price = serializers.DecimalField(
        source="room_type.nightly_price", max_digits=10, decimal_places=2
    )
    amenities = serializers.SerializerMethodField()
    available = serializers.BooleanField()
    total = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)

    def get_amenities(self, option) -> list[str]:
        """Return the amenity names, A to Z."""
        return sorted(amenity.name for amenity in option["room_type"].amenities.all())

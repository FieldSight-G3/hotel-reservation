"""Serializers for the booking API (``docs/booking-api.md``)."""

from rest_framework import serializers

from apps.reservations.hotel_time import hotel_today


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

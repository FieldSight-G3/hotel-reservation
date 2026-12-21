"""Serializers for the room catalog API (``docs/rooms-api.md``)."""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.catalog.models import Amenity, Room, RoomType


class ModelCleanMixin:
    """Run the model's ``clean()`` before saving, so its rules come back as field errors.

    The catalog models check rules that read reservations in ``clean()``, such as "don't lower
    capacity below a booked stay". DRF doesn't call ``clean()`` itself. The database triggers
    are still the real guarantee; this only turns their cases into readable 400s.
    """

    def validate(self, attrs):
        """Apply the changes to a copy of the object and run its ``clean()``."""
        attrs = super().validate(attrs)
        # Many-to-many values (lists) can't be set on an instance, and clean() doesn't read them.
        changes = {name: value for name, value in attrs.items() if not isinstance(value, list)}
        instance = self.instance or self.Meta.model()
        before = {name: getattr(instance, name) for name in changes} if self.instance else {}
        for name, value in changes.items():
            setattr(instance, name, value)
        try:
            instance.clean()
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                error.message_dict if hasattr(error, "error_dict") else error.messages
            ) from error
        finally:
            for name, value in before.items():  # Leave the saved object alone until save().
                setattr(instance, name, value)
        return attrs


class AmenitySerializer(serializers.ModelSerializer):
    """An amenity, such as Wi-Fi."""

    class Meta:
        model = Amenity
        fields = ["id", "name"]


class RoomTypeSerializer(ModelCleanMixin, serializers.ModelSerializer):
    """A room type. ``amenities`` are read and written as names, for example ``["Wi-Fi"]``."""

    amenities = serializers.SlugRelatedField(
        slug_field="name", many=True, queryset=Amenity.objects.all(), required=False
    )
    nightly_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0)
    max_guests = serializers.IntegerField(min_value=1, max_value=32767)

    class Meta:
        model = RoomType
        fields = ["id", "name", "description", "max_guests", "nightly_price", "amenities"]


class RoomSerializer(ModelCleanMixin, serializers.ModelSerializer):
    """A bookable room. ``room_type`` is written as an id; its name is read alongside."""

    room_type_name = serializers.CharField(source="room_type.name", read_only=True)

    class Meta:
        model = Room
        fields = ["id", "number", "floor", "room_type", "room_type_name", "is_active"]

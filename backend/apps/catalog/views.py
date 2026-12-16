"""The room catalog API: room types, rooms and amenities (``docs/rooms-api.md``).

Anyone may read, signed in or not, so guests can browse before creating an account. Only
Managers and Admins may change anything (``IsManagerOrReadOnly``).
"""

from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from rest_framework import serializers, status, viewsets

from apps.accounts.permissions import IsManagerOrReadOnly
from apps.accounts.roles import Role, has_role
from apps.catalog.models import Amenity, Room, RoomType
from apps.catalog.serializers import AmenitySerializer, RoomSerializer, RoomTypeSerializer
from apps.core.exceptions import ApiError


class CatalogViewSet(viewsets.ModelViewSet):
    """Shared behaviour: role-based writes, and database refusals as readable errors."""

    permission_classes = [IsManagerOrReadOnly]
    #: Why a delete was refused because something still uses the record.
    in_use_message = "This is still in use, so it can't be deleted."

    def perform_create(self, serializer):
        """Create, reporting a database refusal as a 409."""
        self._save(serializer)

    def perform_update(self, serializer):
        """Update, reporting a database refusal as a 409."""
        self._save(serializer)

    def perform_destroy(self, instance):
        """Delete, or answer 409 ``in_use`` if something still points at the record."""
        try:
            instance.delete()
        except ProtectedError as error:
            raise ApiError("in_use", self.in_use_message, status.HTTP_409_CONFLICT) from error

    def _save(self, serializer):
        """Save, turning a database rule the serializer couldn't foresee into a 409.

        The serializer runs the model's checks first. A trigger can still refuse when another
        request changed reservations in between, which is what this catches.
        """
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError as error:
            raise ApiError(
                "conflict",
                "That change clashes with a current or upcoming reservation. Reload and try again.",
                status.HTTP_409_CONFLICT,
            ) from error


class AmenityViewSet(CatalogViewSet):
    """Amenities such as Wi-Fi, for room types to list."""

    queryset = Amenity.objects.all()
    serializer_class = AmenitySerializer


class RoomTypeViewSet(CatalogViewSet):
    """Room types with their nightly rate, capacity and amenities."""

    queryset = RoomType.objects.prefetch_related("amenities")
    serializer_class = RoomTypeSerializer
    in_use_message = "This room type still has rooms. Move or delete them first."


class RoomViewSet(CatalogViewSet):
    """Rooms. Guests and visitors see active rooms only; Managers also see inactive ones.

    Filters: ``?room_type=<id>``, ``?floor=<n>``, and for Managers ``?is_active=true|false``.
    """

    serializer_class = RoomSerializer
    in_use_message = "This room has reservations, so it can't be deleted. Make it inactive instead."

    def get_queryset(self):
        """Rooms the user may see, narrowed by the query's filters."""
        rooms = Room.objects.select_related("room_type")
        params = self.request.query_params
        if not has_role(self.request.user, Role.MANAGER):
            rooms = rooms.filter(is_active=True)
        elif params.get("is_active") in ("true", "false"):
            rooms = rooms.filter(is_active=params["is_active"] == "true")
        for field in ("room_type", "floor"):
            value = params.get(field)
            if value is None:
                continue
            if not value.lstrip("-").isdigit():
                raise serializers.ValidationError({field: ["Enter a whole number."]})
            rooms = rooms.filter(**{field: int(value)})
        return rooms

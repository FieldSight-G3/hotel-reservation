"""Models for the hotel's rooms and what guests can book.

Each room type has one nightly rate (no separate rate table). A room takes its guest capacity
from its room type. A room block closes a room for a period set by a manager.

The ``clean`` methods check room types, rooms and blocks against reservations, so a form such as
the admin's can show an error instead of failing on save; the database triggers stay the real
guarantee. They import the reservations app inside the method, so loading the catalog doesn't
need it.
"""

from django.core.exceptions import ValidationError
from django.db import models


class Amenity(models.Model):
    """A feature of a room type, such as Wi-Fi or a pool."""

    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "amenities"

    def __str__(self) -> str:
        """Return the amenity's name."""
        return self.name

class RoomType(models.Model):
    """A category of room with a nightly rate and a maximum number of guests."""

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    max_guests = models.PositiveSmallIntegerField()
    nightly_price = models.DecimalField(max_digits=10, decimal_places=2)
    amenities = models.ManyToManyField(Amenity, blank=True, related_name="room_types")

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(max_guests__gte=1), name="roomtype_max_guests_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(nightly_price__gte=0), name="roomtype_rate_nonnegative"
            )
        ]

    def __str__(self) -> str:
        """Return the room type's name."""
        return self.name

    def clean(self) -> None:
        """Check that the guest limit still fits every held or confirmed stay that hasn't ended.

        Raises:
            ValidationError: If such a stay in one of this type's rooms has more guests than
                ``max_guests``.

        """
        from apps.reservations.availability import current_and_future_reservations
        if self.pk is None or self.max_guests is None:
            return
        too_many = current_and_future_reservations().filter(
            room__room_type=self, num_guests__gt=self.max_guests
        )
        largest = too_many.order_by("-num_guests").first()
        if largest is not None:
            raise ValidationError({
                "max_guests": f"{largest.room} has a reservation for {largest.num_guests} guests."
            })

class Room(models.Model):
    """A bookable room. Its guest capacity is its room type's."""

    number = models.CharField(max_length=10, unique=True)
    room_type = models.ForeignKey(RoomType, on_delete=models.PROTECT, related_name="rooms")
    floor = models.SmallIntegerField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["number"]

    def __str__(self) -> str:
        """Return the room number."""
        return f"Room {self.number}"

    def clean(self) -> None:
        """Check that the room type holds every held or confirmed stay here that hasn't ended.

        Raises:
            ValidationError: If such a stay has more guests than the room type's ``max_guests``.

        """
        from apps.reservations.availability import current_and_future_reservations
        if self.pk is None or self.room_type_id is None:
            return
        capacity = self.room_type.max_guests
        too_many = current_and_future_reservations().filter(room=self, num_guests__gt=capacity)
        largest = too_many.order_by("-num_guests").first()
        if largest is not None:
            raise ValidationError({
                "room_type": f"{self.room_type} holds at most {capacity} guests, but this room "
                f"has a reservation for {largest.num_guests}."
            })

class RoomBlock(models.Model):
    """A period when a room can't be booked, such as for repairs.

    The block covers ``start_date`` up to but not including ``end_date``, the same way a stay
    covers check-in up to check-out.
    """

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="blocks")
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["start_date"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gt=models.F("start_date")),
                name="roomblock_end_after_start"
            )
        ]

    def __str__(self) -> str:
        """Return the room and the blocked dates."""
        return f"{self.room} blocked {self.start_date} to {self.end_date}"

    def clean(self) -> None:
        """Check that no held or confirmed reservation takes the room during the block.

        Raises:
            ValidationError: If such a reservation overlaps the block.

        """
        from apps.reservations.availability import overlapping_reservations
        dates_set = self.start_date and self.end_date and self.start_date < self.end_date
        if self.room_id is None or not dates_set:
            return
        if overlapping_reservations(self.room, self.start_date, self.end_date).exists():
            message = f"{self.room} has a held or confirmed reservation in that period."
            raise ValidationError(message)

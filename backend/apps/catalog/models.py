"""Models for the hotel's rooms and what guests can book.

Each room type has one nightly rate (no separate rate table). A room takes its guest capacity
from its room type. A room block closes a room for a period set by a manager.
"""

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

"""Models for the hotel's rooms and what guests can book.

The ``clean`` methods let a form show an error early; the database triggers are the real guarantee.
"""

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver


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
            ),
        ]

    def __str__(self) -> str:
        """Return the room type's name."""
        return self.name

    def clean(self) -> None:
        """Reject a guest limit that is lower than a current or future stay's guests."""
        # Imported here because the reservations app imports this one.
        from apps.reservations.availability import current_and_future_reservations

        if self.pk is None or self.max_guests is None:
            return
        too_many = current_and_future_reservations().filter(
            room__room_type=self, num_guests__gt=self.max_guests
        )
        largest = too_many.order_by("-num_guests").first()
        if largest is not None:
            raise ValidationError(
                {"max_guests": f"{largest.room} has a reservation for {largest.num_guests} guests."}
            )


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
        """Reject a room type that is too small for a current or future stay in this room."""
        from apps.reservations.availability import current_and_future_reservations

        if self.pk is None or self.room_type_id is None:
            return
        capacity = self.room_type.max_guests
        too_many = current_and_future_reservations().filter(room=self, num_guests__gt=capacity)
        largest = too_many.order_by("-num_guests").first()
        if largest is not None:
            raise ValidationError(
                {
                    "room_type": f"{self.room_type} holds at most {capacity} guests, but this room "
                    f"has a reservation for {largest.num_guests}."
                }
            )


class RoomImage(models.Model):
    """A photo of a room, for guests to see what it looks like. The first one is the cover."""

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="rooms/")
    #: Describes the photo for guests using a screen reader, for example "Queen bed by the window".
    alt_text = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        """Return the room and the photo's description."""
        return f"{self.room}: {self.alt_text}"


@receiver(post_delete, sender=RoomImage)
def delete_image_file(sender, instance: RoomImage, **kwargs) -> None:
    """Remove the photo's file when its record goes, including when its room is deleted."""
    instance.image.delete(save=False)


class RoomBlock(models.Model):
    """A period when a room can't be booked, such as for repairs.

    Like a stay, it runs from ``start_date`` up to but not including ``end_date``.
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
                name="roomblock_end_after_start",
            )
        ]

    def __str__(self) -> str:
        """Return the room and the blocked dates."""
        return f"{self.room} blocked {self.start_date} to {self.end_date}"

    def clean(self) -> None:
        """Reject a block that overlaps a held or confirmed reservation."""
        from apps.reservations.availability import overlapping_reservations

        dates_set = self.start_date and self.end_date and self.start_date < self.end_date
        if self.room_id is None or not dates_set:
            return
        if overlapping_reservations(self.room, self.start_date, self.end_date).exists():
            message = f"{self.room} has a held or confirmed reservation in that period."
            raise ValidationError(message)

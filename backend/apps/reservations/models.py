"""The reservation model and the database rules that protect it.

A stay covers ``check_in`` up to but not including ``check_out``, so one guest can check out
the same day the next one checks in. Only held and confirmed reservations take a room. The
capacity and room block rules read other tables, so they are triggers in migrations
``0002_capacity_trigger`` and ``0003_room_block_trigger`` rather than constraints here (``0004``
makes the capacity triggers use the hotel's date).
``Reservation.clean`` checks the same rules first, so a form such as the admin's can show an
error instead of failing on save; the database stays the real guarantee.

Each reservation stores its full refund deadline. ``Reservation.save`` sets it and makes sure a
change can only keep it or bring it forward, so moving a stay can't extend the refund window.
"""

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.db import models

from apps.reservations.hotel_time import hotel_today, normal_refund_deadline


def date_range(start: str, end: str) -> models.Func:
    """Build the SQL ``daterange(start, end, '[)')`` from two date fields.

    Args:
        start: The name of the field holding the first day.
        end: The name of the field holding the day after the last.

    Returns:
        A range from the start date up to but not including the end date.

    """
    return models.Func(
        models.F(start),
        models.F(end),
        models.Value("[)"),
        function="daterange",
        output_field=DateRangeField()
    )

class Reservation(models.Model):
    """A guest's stay in one room."""

    class Status(models.TextChoices):
        HELD = "held"
        CONFIRMED = "confirmed"
        CANCELLED = "cancelled"
        EXPIRED = "expired"

    ACTIVE_STATUSES = [Status.HELD, Status.CONFIRMED]

    guest = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reservations"
    )
    room = models.ForeignKey("catalog.Room", on_delete=models.PROTECT, related_name="reservations")
    check_in = models.DateField()
    check_out = models.DateField()
    num_guests = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.HELD)
    hold_expires_at = models.DateTimeField(null=True, blank=True)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    # The last moment the guest can cancel for a full refund. Filled in by save().
    refund_deadline = models.DateTimeField(blank=True)
    replaces = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="upgrades"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["check_in"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(check_out__gt=models.F("check_in")),
                name="reservation_checkout_after_checkin"
            ),
            models.CheckConstraint(
                condition=models.Q(num_guests__gte=1), name="reservation_guest_count_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(total_price__gte=0), name="reservation_total_nonnegative"
            ),
            models.CheckConstraint(
                condition=~models.Q(status="held") | models.Q(hold_expires_at__isnull=False),
                name="reservation_hold_has_expiry"
            ),
            ExclusionConstraint(
                name="reservation_no_overlapping_active_stays",
                expressions=[
                    ("room", RangeOperators.EQUAL),
                    (date_range("check_in", "check_out"), RangeOperators.OVERLAPS)
                ],
                condition=models.Q(status__in=["held", "confirmed"])
            )
        ]

    def __str__(self) -> str:
        """Return the room, dates and status."""
        return f"{self.room} from {self.check_in} to {self.check_out} ({self.status})"

    def save(self, *args, **kwargs) -> None:
        """Save the reservation, first setting or bringing forward its refund deadline.

        A new reservation gets the normal deadline for its check-in date (48 hours before
        check-in), or its original's deadline when it's an upgrade hold. After that a change
        keeps the deadline or brings it forward, never later: the deadline becomes the earlier
        of the current one and the new stay's normal one. See ``docs/decisions.md``.
        """
        normal = normal_refund_deadline(self.check_in)
        if self.refund_deadline is None:
            self.refund_deadline = self.replaces.refund_deadline if self.replaces else normal
        self.refund_deadline = min(self.refund_deadline, normal)
        super().save(*args, **kwargs)

    def clean(self) -> None:
        """Check that a held or confirmed stay fits its room and the room is free for it.

        Fields that failed their own validation may be missing, so each check runs only when
        the fields it needs are set.

        Raises:
            ValidationError: If another stay or a room block overlaps this one, or it has more
                guests than the room holds.

        """
        # Imported here because the availability service imports this module.
        from apps.reservations.availability import overlapping_blocks, overlapping_reservations
        if self.status not in self.ACTIVE_STATUSES or self.room_id is None:
            return
        room, check_in, check_out = self.room, self.check_in, self.check_out
        errors = {}
        if check_in and check_out and check_in < check_out:
            if overlapping_reservations(room, check_in, check_out, ignoring=self).exists():
                errors["room"] = f"{room} is already held or booked for some of these nights."
            elif overlapping_blocks(room, check_in, check_out).exists():
                errors["room"] = f"{room} is blocked for some of these nights."
        capacity = room.room_type.max_guests
        stay_not_ended = check_out and check_out > hotel_today()
        if self.num_guests and stay_not_ended and self.num_guests > capacity:
            errors["num_guests"] = f"{room} holds at most {capacity} guests."
        if errors:
            raise ValidationError(errors)

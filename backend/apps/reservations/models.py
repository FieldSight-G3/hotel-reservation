"""The reservation model.

A stay runs from ``check_in`` up to but not including ``check_out``. The capacity and room block
rules read other tables, so they are triggers in the migrations rather than constraints.
"""

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.db import models

from apps.reservations.hotel_time import hotel_today, normal_refund_deadline


def date_range(start: str, end: str) -> models.Func:
    """Build a date range that includes ``start`` and leaves out ``end``."""
    return models.Func(
        models.F(start),
        models.F(end),
        models.Value("[)"),
        function="daterange",
        output_field=DateRangeField(),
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
                name="reservation_checkout_after_checkin",
            ),
            models.CheckConstraint(
                condition=models.Q(num_guests__gte=1), name="reservation_guest_count_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(total_price__gte=0), name="reservation_total_nonnegative"
            ),
            models.CheckConstraint(
                condition=~models.Q(status="held") | models.Q(hold_expires_at__isnull=False),
                name="reservation_hold_has_expiry",
            ),
            ExclusionConstraint(
                name="reservation_no_overlapping_active_stays",
                expressions=[
                    ("room", RangeOperators.EQUAL),
                    (date_range("check_in", "check_out"), RangeOperators.OVERLAPS),
                ],
                condition=models.Q(status__in=["held", "confirmed"]),
            ),
        ]

    def __str__(self) -> str:
        """Return the room, dates and status."""
        return f"{self.room} from {self.check_in} to {self.check_out} ({self.status})"

    def save(self, *args, **kwargs) -> None:
        """Save the reservation, setting a refund deadline that a change can never push later.

        A new reservation gets the normal deadline, or its original's when it's an upgrade.
        """
        normal = normal_refund_deadline(self.check_in)
        if self.refund_deadline is None:
            self.refund_deadline = self.replaces.refund_deadline if self.replaces else normal
        self.refund_deadline = min(self.refund_deadline, normal)
        super().save(*args, **kwargs)

    def clean(self) -> None:
        """Reject a stay that overlaps another stay or block, or has too many guests for the room.

        Fields that failed their own validation may be missing, so each check needs its fields.
        """
        # Imported here because availability imports this module.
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

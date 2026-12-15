"""The reservation model and the database rules that protect it.

A stay covers ``check_in`` up to but not including ``check_out``, so one guest can check out
the same day the next one checks in. Only held and confirmed reservations take a room. The
capacity and room block rules read other tables, so they are triggers in migrations
``0002_capacity_trigger`` and ``0003_room_block_trigger`` rather than constraints here.
"""

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.db import models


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

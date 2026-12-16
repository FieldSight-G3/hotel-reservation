"""Django admin page for reservations."""

from django.contrib import admin

from apps.reservations.models import Reservation


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    """Admin page for reservations."""

    list_display = ["id", "guest", "room", "check_in", "check_out", "num_guests", "status"]
    list_filter = ["status"]
    search_fields = ["guest__email", "room__number"]
    raw_id_fields = ["guest", "room", "replaces"]
    # Reservation.save sets the deadline and only ever brings it forward, so it isn't edited here.
    readonly_fields = ["refund_deadline"]
    date_hierarchy = "check_in"

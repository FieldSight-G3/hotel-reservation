"""App config for reservations: a guest's stay in a room."""

from django.apps import AppConfig


class ReservationsConfig(AppConfig):
    """Configuration for the ``apps.reservations`` app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.reservations"

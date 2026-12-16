"""App config for booking: availability search (#11) and holding a room (#12)."""

from django.apps import AppConfig


class BookingConfig(AppConfig):
    """Configuration for the ``apps.booking`` app. It has no models of its own."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.booking"

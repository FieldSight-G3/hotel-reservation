"""App config for the room catalog: room types, rooms, amenities and room blocks."""

from django.apps import AppConfig


class CatalogConfig(AppConfig):
    """Configuration for the ``apps.catalog`` app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.catalog"

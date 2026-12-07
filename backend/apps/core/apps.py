"""App config for shared, cross-cutting API pieces (health check, common utilities)."""

from django.apps import AppConfig


class CoreConfig(AppConfig):
    """Configuration for the ``apps.core`` app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"

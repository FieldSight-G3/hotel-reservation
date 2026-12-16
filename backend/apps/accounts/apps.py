"""App config for user accounts, roles and permissions."""

from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """Configuration for the ``apps.accounts`` app.

    Connects the signal that puts every new user in the Guest role.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
    verbose_name = "Accounts"

    def ready(self) -> None:
        """Register signal handlers."""
        from . import signals  # noqa: F401

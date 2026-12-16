"""Signal handlers for the accounts app."""

from typing import Any

from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .roles import Role, set_role


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def make_new_users_guests(
    sender: Any, instance: Any, created: bool, raw: bool, **kwargs: Any
) -> None:
    """Put every newly created user in the Guest role.

    Runs for sign-ups, social sign-ins, ``createsuperuser`` and the Django
    admin alike. Skipped for fixture loading (``raw``). ``bulk_create`` does
    not send signals, so seed scripts must call :func:`set_role` themselves.
    """
    if created and not raw:
        set_role(instance, Role.GUEST)

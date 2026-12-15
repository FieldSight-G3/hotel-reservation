"""``manage.py set_role <email> <Role>``: give a user a role.

Example::

    uv run python manage.py set_role manager@example.com Manager
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.accounts.models import User
from apps.accounts.roles import ROLE_NAMES, set_role


class Command(BaseCommand):
    """Set a user's role to Guest, Manager or Admin."""

    help = "Set a user's role (Guest, Manager or Admin)."

    def add_arguments(self, parser: CommandParser) -> None:
        """Declare the email and role arguments."""
        parser.add_argument("email", help="The user's email address (any capitalization).")
        parser.add_argument("role", choices=ROLE_NAMES, help="The new role.")

    def handle(self, *args: Any, email: str, role: str, **options: Any) -> None:
        """Look the user up and replace their role."""
        try:
            user = User.objects.get(email__iexact=email.strip())
        except User.DoesNotExist as exc:
            raise CommandError(f"No user with email {email!r}.") from exc

        set_role(user, role)
        self.stdout.write(self.style.SUCCESS(f"{user.email} is now {role}."))
        if user.is_superuser:
            self.stderr.write(
                self.style.WARNING(
                    f"{user.email} is a superuser, so they still count as Admin everywhere."
                )
            )

"""``manage.py expire_upgrades``: free rooms held for upgrades that were never paid for."""

from django.core.management.base import BaseCommand

from apps.modifications.services import release_expired_upgrades


class Command(BaseCommand):
    """Expire held upgrades whose time ran out and cancel their payments."""

    help = "Expire held upgrades whose 15 minutes have run out, cancelling their open payments."

    def handle(self, *args, **options):
        """Release the upgrades and say how many."""
        released = release_expired_upgrades()
        self.stdout.write(f"Released {released} expired upgrade{'' if released == 1 else 's'}.")

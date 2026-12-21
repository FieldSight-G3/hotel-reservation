"""``manage.py release_expired_holds``: free rooms whose 15-minute hold ran out unpaid.

Meant to run every minute (EventBridge Scheduler in production, RFP A.8.2). Availability and new
holds also release expired holds first, so a guest never waits for this.
"""

from django.core.management.base import BaseCommand

from apps.booking.holds import release_expired_holds


class Command(BaseCommand):
    """Mark every expired hold as ``expired``."""

    help = "Mark holds whose 15 minutes have run out as expired, freeing their rooms."

    def handle(self, *args, **options):
        """Release the holds and say how many."""
        released = release_expired_holds()
        self.stdout.write(f"Released {released} expired hold{'' if released == 1 else 's'}.")

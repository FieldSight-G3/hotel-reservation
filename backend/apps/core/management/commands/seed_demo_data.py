"""``manage.py seed_demo_data``: load sample rooms, accounts and reservations."""

import os

from django.core.management.base import BaseCommand

from apps.core.demo_data import DEMO_DOMAIN, seed


class Command(BaseCommand):
    """Load the demo data described in ``apps.core.demo_data``. Safe to run more than once."""

    help = (
        "Load 3 room types, 20 rooms, 10 guests and 30 reservations for demos. "
        "Running it again changes nothing; --reset redates the reservations from today."
    )

    def add_arguments(self, parser):
        """Add ``--password`` and ``--reset``."""
        parser.add_argument(
            "--password",
            default=os.environ.get("DEMO_PASSWORD"),
            help=(
                "Password for new demo accounts (default: the DEMO_PASSWORD environment "
                "variable). Without one, demo guests can't sign in and the manager and admin "
                "accounts are skipped."
            ),
        )
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Replace the demo reservations with fresh ones dated from today.",
        )

    def handle(self, *args, password=None, reset=False, **options):
        """Seed, then say what was created and how to sign in."""
        report = seed(password, reset=reset)
        self.stdout.write(
            f"Created {report.room_types} room types, {report.rooms} rooms, "
            f"{report.accounts} accounts and {report.reservations} reservations."
        )
        if report.reservations_skipped:
            self.stdout.write(
                "Demo reservations already exist, so none were added. "
                "Use --reset to redate them from today."
            )
        if password:
            self.stdout.write(
                f"Sign in as guest01@{DEMO_DOMAIN} to guest10@{DEMO_DOMAIN}, "
                f"manager@{DEMO_DOMAIN} or admin@{DEMO_DOMAIN} with the password you gave."
            )
        else:
            self.stdout.write(
                self.style.WARNING(
                    "No --password or DEMO_PASSWORD: demo guests can't sign in, and the "
                    "manager and admin accounts were not created."
                )
            )

"""``manage.py retry_refunds``: send cancel and change refunds that Stripe failed to take."""

from django.core.management.base import BaseCommand

from apps.modifications.services import retry_pending_refunds


class Command(BaseCommand):
    """Retry pending refunds for their first planned amounts."""

    help = "Send again the cancel, change and upgrade refunds left pending by a Stripe failure."

    def handle(self, *args, **options):
        """Retry the refunds and say how many went through."""
        sent = retry_pending_refunds()
        self.stdout.write(f"Sent {sent} pending refund{'' if sent == 1 else 's'}.")

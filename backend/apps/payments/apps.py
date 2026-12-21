"""App config for payments: Stripe charges, refunds and webhooks."""

from django.apps import AppConfig


class PaymentsConfig(AppConfig):
    """Configuration for the ``apps.payments`` app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.payments"

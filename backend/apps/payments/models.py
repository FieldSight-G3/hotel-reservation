"""Records of money moving through Stripe.

Only Stripe IDs are stored, never card data. A ``Payment`` is one Payment Intent and a ``Refund``
is money returned from one payment. Create and change them through :mod:`apps.payments.services`,
which keeps these rows and Stripe in step.
"""

from django.db import models


class Payment(models.Model):
    """One charge for a reservation.

    A declined card leaves the payment ``failed`` but still open: the guest retries the same
    Payment Intent, so a reservation can't be charged twice.
    """

    class Status(models.TextChoices):
        """Where the payment has got to."""

        REQUIRES_PAYMENT = "requires_payment"
        FAILED = "failed"
        SUCCEEDED = "succeeded"
        CANCELLED = "cancelled"

    OPEN_STATUSES = [Status.REQUIRES_PAYMENT, Status.FAILED]

    reservation = models.ForeignKey(
        "reservations.Reservation", on_delete=models.PROTECT, related_name="payments"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.REQUIRES_PAYMENT
    )
    stripe_payment_intent_id = models.CharField(max_length=255, blank=True)
    idempotency_key = models.CharField(max_length=255, unique=True)
    failure_message = models.CharField(max_length=500, blank=True)
    receipt_url = models.URLField(max_length=500, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0), name="payment_amount_positive"
            ),
            models.CheckConstraint(
                condition=~models.Q(status="succeeded")
                | (models.Q(paid_at__isnull=False) & ~models.Q(stripe_payment_intent_id="")),
                name="payment_succeeded_has_intent_and_date",
            ),
            models.UniqueConstraint(
                fields=["stripe_payment_intent_id"],
                condition=~models.Q(stripe_payment_intent_id=""),
                name="payment_stripe_intent_unique",
            ),
            models.UniqueConstraint(
                fields=["reservation"],
                condition=~models.Q(status="cancelled"),
                name="payment_one_live_per_reservation",
            ),
        ]

    def __str__(self) -> str:
        """Return the amount, reservation and status."""
        return f"${self.amount} for reservation {self.reservation_id} ({self.status})"


class Refund(models.Model):
    """Money returned to the guest from one payment.

    The row is saved as ``pending`` before Stripe is called, so a crash can't lose track of a
    refund. Pending refunds count as already returned when working out what is left to refund.
    """

    class Status(models.TextChoices):
        """Where the refund has got to."""

        PENDING = "pending"
        SUCCEEDED = "succeeded"
        FAILED = "failed"

    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    stripe_refund_id = models.CharField(max_length=255, blank=True)
    idempotency_key = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="refund_amount_positive"),
            models.UniqueConstraint(
                fields=["stripe_refund_id"],
                condition=~models.Q(stripe_refund_id=""),
                name="refund_stripe_id_unique",
            ),
            models.UniqueConstraint(
                fields=["payment", "idempotency_key"], name="refund_key_unique_per_payment"
            ),
        ]

    def __str__(self) -> str:
        """Return the amount, payment and status."""
        return f"${self.amount} back from payment {self.payment_id} ({self.status})"


class StripeEvent(models.Model):
    """A webhook event that has been handled, so a repeat delivery is ignored."""

    event_id = models.CharField(max_length=255, unique=True)
    event_type = models.CharField(max_length=100)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-received_at"]

    def __str__(self) -> str:
        """Return the event type and Stripe's ID."""
        return f"{self.event_type} ({self.event_id})"

"""Stripe's webhook: Stripe tells the app when a payment succeeds or fails.

Every event is checked against ``settings.STRIPE_WEBHOOK_SECRET`` before anything is read from it.
An event is recorded only after it has been handled, so if handling fails part way, Stripe sends it
again and the next attempt finishes the job. Each step is safe to repeat, so two copies of one event
arriving at once can't charge, confirm or refund twice.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import stripe
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.reservations.models import Reservation

from .exceptions import PaymentError
from .models import Payment, Refund, StripeEvent
from .services import amount_paid, refund_reservation

logger = logging.getLogger(__name__)

#: How old a signed event may be, in seconds, so a captured one can't be replayed later.
TOLERANCE = 300
#: What a guest sees when Stripe's reason for a failure isn't meant for guests.
GENERIC_FAILURE = "Your payment didn't go through. Please try again or use another card."


class InvalidSignature(PaymentError):
    """The request isn't signed with the webhook secret, so it didn't come from Stripe."""

    code = "invalid_signature"
    status_code = 400


class WebhookNotConfigured(PaymentError):
    """``STRIPE_WEBHOOK_SECRET`` is missing, so no event can be trusted. Stripe will retry."""

    code = "webhook_not_configured"
    status_code = 503


def verify_event(payload: bytes, signature: str) -> dict[str, Any]:
    """Check that an event came from Stripe and return it.

    Args:
        payload: The request body, exactly as received.
        signature: The ``Stripe-Signature`` header.

    Returns:
        The event as plain dictionaries.

    Raises:
        WebhookNotConfigured: If there is no webhook secret.
        InvalidSignature: If the signature is missing, wrong or too old, or the body isn't JSON.

    """
    secret = settings.STRIPE_WEBHOOK_SECRET
    if not secret:
        raise WebhookNotConfigured("Stripe webhooks aren't set up yet.")
    try:
        stripe.WebhookSignature.verify_header(payload, signature, secret, TOLERANCE)
        event = json.loads(payload)
    except (stripe.SignatureVerificationError, UnicodeDecodeError, ValueError) as error:
        raise InvalidSignature("This request isn't signed by Stripe.") from error
    if not isinstance(event, dict) or "id" not in event or "type" not in event:
        raise InvalidSignature("This request isn't a Stripe event.")
    return event


def handle_event(event: dict[str, Any]) -> None:
    """Act on a verified event once, ignoring repeats and types the app doesn't use.

    Raises:
        GatewayError: If a refund couldn't reach Stripe. The event isn't recorded, so Stripe
            sends it again.

    """
    if StripeEvent.objects.filter(event_id=event["id"]).exists():
        return
    handler = HANDLERS.get(event["type"])
    if handler is not None:
        handler(event["data"]["object"])
    try:
        StripeEvent.objects.create(event_id=event["id"], event_type=event["type"])
    except IntegrityError:
        pass  # Another copy of the event finished first; every step above is safe to repeat.


def _find_payment(intent: dict[str, Any]) -> Payment | None:
    """Return the payment for a Payment Intent, or ``None`` if this app didn't create it."""
    payment = Payment.objects.filter(stripe_payment_intent_id=intent["id"]).first()
    if payment is None:
        # Another app or a recreated database can share a Stripe test account.
        logger.info("Ignoring Stripe event for unknown Payment Intent %s.", intent["id"])
    return payment


def payment_succeeded(intent: dict[str, Any]) -> None:
    """Record the payment, then confirm what it paid for."""
    payment = _find_payment(intent)
    if payment is None:
        return
    with transaction.atomic(durable=True):
        locked = Payment.objects.select_for_update().get(pk=payment.pk)
        if locked.status == Payment.Status.CANCELLED:
            # Stripe refuses to cancel a paid intent, and a payment is only marked cancelled once
            # Stripe has cancelled its intent, so this means a bug. Leave it for a person to check.
            logger.error("Cancelled payment %s was paid at Stripe. Refund it by hand.", locked.pk)
            return
        if locked.status != Payment.Status.SUCCEEDED:
            locked.status = Payment.Status.SUCCEEDED
            locked.paid_at = timezone.now()
            locked.failure_message = ""
            locked.save(update_fields=["status", "paid_at", "failure_message", "updated_at"])
    confirm_paid_reservation(locked.reservation)


def payment_failed(intent: dict[str, Any]) -> None:
    """Record why a payment failed. The hold stays, so the guest can retry the same payment."""
    payment = _find_payment(intent)
    if payment is None:
        return
    error = intent.get("last_payment_error") or {}
    # Stripe writes card errors (declines, wrong CVC, expired cards) for customers to read.
    message = error.get("message") if error.get("type") == "card_error" else None
    # A late failure must never undo a success, so only an open payment changes.
    Payment.objects.filter(pk=payment.pk, status__in=Payment.OPEN_STATUSES).update(
        status=Payment.Status.FAILED,
        failure_message=(message or GENERIC_FAILURE)[:500],
        updated_at=timezone.now(),
    )


def confirm_paid_reservation(reservation: Reservation) -> bool:
    """Confirm a paid reservation, or refund it if it can't be confirmed any more.

    Returns:
        ``True`` if the reservation is confirmed, ``False`` if the guest was refunded instead.

    """
    if reservation.replaces_id is not None:
        from apps.modifications.services import complete_upgrade

        return complete_upgrade(reservation)
    return confirm_booking(reservation)


def confirm_booking(reservation: Reservation) -> bool:
    """Confirm a paid new booking, or refund it if its hold was released first.

    A hold whose time has run out but that hasn't been released yet still has its room, because
    the database counts held stays as taken, so it is confirmed. Safe to call again.

    Returns:
        ``True`` if the booking is confirmed, ``False`` if the guest was refunded instead.

    """
    with transaction.atomic(durable=True):
        locked = Reservation.objects.select_for_update().get(pk=reservation.pk)
        if locked.status == Reservation.Status.HELD:
            locked.status = Reservation.Status.CONFIRMED
            locked.save(update_fields=["status", "updated_at"])
        if locked.status == Reservation.Status.CONFIRMED:
            return True
    logger.warning("Refunding reservation %s: it was paid after its hold ended.", locked.pk)
    key = f"unclaimed-{locked.pk}"
    # A retry after Stripe failed must ask for the amount first planned. That refund is still
    # pending, so amount_paid() no longer counts it and would refund nothing.
    planned = Refund.objects.filter(payment__reservation=locked, idempotency_key=key)
    amount = planned.aggregate(total=Sum("amount"))["total"] or amount_paid(locked)
    refund_reservation(locked, amount, key=key)
    return False


HANDLERS = {
    "payment_intent.succeeded": payment_succeeded,
    "payment_intent.payment_failed": payment_failed,
}

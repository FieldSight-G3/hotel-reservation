"""Payment operations for the rest of the app. See ``docs/payments-api.md``.

Each operation saves what it is about to do, commits, then calls the gateway. A crash or a lost
reply therefore never leaves money moved without a record, and repeating the call finishes the
same operation instead of starting another. That only works if the first save really commits, so
the functions that call the gateway raise ``RuntimeError`` inside ``transaction.atomic()``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from uuid import uuid4

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.reservations.models import Reservation

from .exceptions import (
    AlreadyPaid,
    HoldExpired,
    IdempotencyConflict,
    NothingToPay,
    RefundNotAllowed,
)
from .gateway import get_gateway
from .models import Payment, Refund

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class PaymentStart:
    """What the browser needs to take a payment."""

    payment: Payment
    client_secret: str = field(repr=False)


def _reservation_chain(reservation: Reservation) -> list[int]:
    """List the reservation's ID and those of the reservations it replaced, newest first."""
    ids: list[int] = []
    current: Reservation | None = reservation
    while current is not None and current.pk not in ids:
        ids.append(current.pk)
        current = current.replaces
    return ids


def _refunded(payment: Payment) -> Decimal:
    """Add up the payment's refunds, including pending ones but not failed ones."""
    refunds = payment.refunds.exclude(status=Refund.Status.FAILED)
    return refunds.aggregate(total=Sum("amount"))["total"] or ZERO


def amount_paid(reservation: Reservation) -> Decimal:
    """Work out what the guest has paid for a reservation, less refunds.

    After an upgrade the money is spread over two payments: one for the original reservation and
    one for the difference. Both count, found through ``Reservation.replaces``.

    Args:
        reservation: The reservation, or a held upgrade.

    Returns:
        The net amount paid in dollars.

    """
    payments = Payment.objects.filter(
        reservation__in=_reservation_chain(reservation), status=Payment.Status.SUCCEEDED
    )
    return sum((payment.amount - _refunded(payment) for payment in payments), ZERO)


def amount_due(reservation: Reservation) -> Decimal:
    """Work out what is left to pay: the full price, or just the difference for an upgrade.

    Args:
        reservation: The held reservation.

    Returns:
        The amount in dollars, never negative.

    """
    return max(reservation.total_price - amount_paid(reservation), ZERO)


def _ensure_customer(user: User) -> str:
    """Return the user's Stripe customer ID, creating the customer the first time."""
    if user.stripe_customer_id:
        return user.stripe_customer_id
    customer_id = get_gateway().create_customer(
        email=user.email,
        name=user.get_full_name(),
        # The join time keeps keys distinct when a development database is recreated.
        idempotency_key=f"customer-{user.pk}-{user.date_joined.timestamp()}",
    )
    User.objects.filter(pk=user.pk, stripe_customer_id="").update(stripe_customer_id=customer_id)
    user.refresh_from_db(fields=["stripe_customer_id"])
    return user.stripe_customer_id


def _open_payment(reservation: Reservation) -> Payment:
    """Find or create the reservation's one open payment.

    Locking the reservation makes a double-click wait, then find the first click's payment.
    """
    with transaction.atomic(durable=True):
        locked = Reservation.objects.select_for_update().get(pk=reservation.pk)
        payment = locked.payments.exclude(status=Payment.Status.CANCELLED).first()
        if payment is not None and payment.status == Payment.Status.SUCCEEDED:
            raise AlreadyPaid("This reservation is already paid for.")
        is_held = locked.status == Reservation.Status.HELD
        if not is_held or locked.hold_expires_at <= timezone.now():
            raise HoldExpired("Your hold has ended. Please check availability again.")
        if payment is not None:
            return payment
        due = amount_due(locked)
        if due == ZERO:
            raise NothingToPay("There is nothing left to pay for this reservation.")
        return Payment.objects.create(reservation=locked, amount=due, idempotency_key=str(uuid4()))


def create_payment_intent(reservation: Reservation) -> PaymentStart:
    """Start, or carry on with, paying for a held reservation.

    The server works out the amount. Calling this again, whether from a double-click or a retry
    after a declined card, returns the same Payment Intent.

    Args:
        reservation: A held reservation, or a held upgrade.

    Returns:
        The payment and the client secret that Stripe's payment form needs.

    Raises:
        HoldExpired: If the reservation isn't held any more.
        AlreadyPaid: If it has been paid for.
        NothingToPay: If earlier payments already cover the price.
        GatewayError: If Stripe refuses or can't be reached. Safe to call again.

    """
    payment = _open_payment(reservation)
    gateway = get_gateway()
    if payment.stripe_payment_intent_id:
        intent = gateway.get_intent(payment.stripe_payment_intent_id)
        return PaymentStart(payment, intent.client_secret)

    intent = gateway.create_intent(
        amount=payment.amount,
        customer_id=_ensure_customer(reservation.guest),
        metadata={"payment_id": str(payment.pk), "reservation_id": str(reservation.pk)},
        idempotency_key=payment.idempotency_key,
    )
    still_open = Payment.objects.filter(pk=payment.pk, status__in=Payment.OPEN_STATUSES)
    if not still_open.update(stripe_payment_intent_id=intent.id, updated_at=timezone.now()):
        # The hold was released while Stripe was creating the intent, so nobody may pay it.
        gateway.cancel_intent(intent.id)
        raise HoldExpired("Your hold has ended. Please check availability again.")
    payment.refresh_from_db()
    return PaymentStart(payment, intent.client_secret)


def cancel_open_payment(reservation: Reservation) -> bool:
    """Stop an unpaid reservation from being paid. Call before releasing its hold.

    Args:
        reservation: The held reservation that expired or was abandoned.

    Returns:
        ``True`` if the hold can be released. ``False`` if the guest has already paid, in which
        case leave the reservation alone: Stripe's webhook will confirm it.

    Raises:
        GatewayError: If Stripe can't be reached. Keep the hold and try again later.

    """
    with transaction.atomic(durable=True):
        locked = Reservation.objects.select_for_update().get(pk=reservation.pk)
        payment = locked.payments.exclude(status=Payment.Status.CANCELLED).first()
        if payment is None:
            return True
        if payment.status == Payment.Status.SUCCEEDED:
            return False
        # Claim a payment with no intent yet, unless one is being saved right now.
        unsent = Payment.objects.filter(pk=payment.pk, stripe_payment_intent_id="")
        if unsent.update(status=Payment.Status.CANCELLED, updated_at=timezone.now()):
            return True
        payment.refresh_from_db()

    intent = get_gateway().cancel_intent(payment.stripe_payment_intent_id)
    if intent.status == "succeeded":
        return False
    Payment.objects.filter(pk=payment.pk, status__in=Payment.OPEN_STATUSES).update(
        status=Payment.Status.CANCELLED, updated_at=timezone.now()
    )
    return True


def _plan_refunds(reservation: Reservation, amount: Decimal, key: str) -> list[Refund]:
    """Save the refunds needed to return ``amount``, newest payment first.

    Locking the payments stops two refunds at once from returning more than was paid.
    """
    with transaction.atomic(durable=True):
        payments = list(
            Payment.objects.select_for_update()
            .filter(
                reservation__in=_reservation_chain(reservation), status=Payment.Status.SUCCEEDED
            )
            .order_by("-pk")
        )
        planned = list(Refund.objects.filter(payment__in=payments, idempotency_key=key))
        if planned:
            if sum(refund.amount for refund in planned) != amount:
                raise IdempotencyConflict("This refund was already made for a different amount.")
            return planned
        if reservation.upgrades.filter(status=Reservation.Status.CONFIRMED).exists():
            raise RefundNotAllowed("This reservation was replaced. Refund the new one instead.")

        remaining = amount
        for payment in payments:
            part = min(remaining, payment.amount - _refunded(payment))
            if part > ZERO:
                refund = Refund.objects.create(payment=payment, amount=part, idempotency_key=key)
                planned.append(refund)
                remaining -= part
        if remaining > ZERO:
            raise RefundNotAllowed("That is more than is left to refund.")
        return planned


def refund_reservation(reservation: Reservation, amount: Decimal, key: str) -> list[Refund]:
    """Return money to the guest. The caller decides the amount; this moves it.

    A refund after an upgrade may be split over the upgrade's payment and the original's.

    Args:
        reservation: The reservation to refund. After an upgrade, the new one.
        amount: Dollars to return. Zero does nothing, so a policy's answer can be passed as is.
        key: A name for this refund that stays the same when it is retried, for example
            ``"cancel-42"``.

    Returns:
        The refunds made, or the ones from the first call when the key is repeated.

    Raises:
        ValueError: If the amount is negative.
        RefundNotAllowed: If it's more than is left, or the reservation was replaced.
        IdempotencyConflict: If the key was used for a different amount.
        GatewayError: If Stripe can't be reached. Call again with the same key to finish.

    """
    if amount < ZERO:
        raise ValueError("A refund can't be negative.")
    if amount == ZERO:
        return []
    refunds = _plan_refunds(reservation, amount, key)
    for refund in refunds:
        if refund.stripe_refund_id:
            continue
        intent_id = refund.payment.stripe_payment_intent_id
        result = get_gateway().create_refund(
            intent_id=intent_id,
            amount=refund.amount,
            idempotency_key=f"refund-{intent_id}-{key}",
        )
        refund.stripe_refund_id = result.id
        refund.status = result.status
        refund.save(update_fields=["stripe_refund_id", "status", "updated_at"])
    return refunds

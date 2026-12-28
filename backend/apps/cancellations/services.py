"""Cancelling a reservation: work out the refund, pay it back and release any held upgrade.

Payments commits its own record before it calls Stripe, so its calls run outside our
transactions. Each step locks the reservations it changes again before changing them.
"""

from collections.abc import Iterable
from datetime import datetime
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum

from apps.accounts.roles import Role, has_role
from apps.cancellations.policy import CancellationNotAllowed, refund_for_cancellation
from apps.payments import services as payments
from apps.payments.models import Payment, Refund
from apps.reservations.models import Reservation

ZERO = Decimal("0.00")


def lock_reservation(reservation: Reservation) -> Reservation:
    """Lock the reservation's row and return it fresh. Call it inside a transaction."""
    reservations = Reservation.objects.select_related("room__room_type")
    return reservations.select_for_update(of=("self",)).get(pk=reservation.pk)


def planned_refund(key: str) -> Decimal:
    """Return what was already planned under ``key``, not counting failed refunds."""
    started = Refund.objects.filter(idempotency_key=key).exclude(status=Refund.Status.FAILED)
    return started.aggregate(total=Sum("amount"))["total"] or ZERO


def issue_refund(reservation: Reservation, amount: Decimal, key: str) -> Decimal:
    """Refund up to ``amount`` through Stripe and return what was refunded.

    It never refunds more than the guest paid, so a stay with no payment refunds nothing.
    Repeating a ``key`` finishes the first refund for its first amount instead of making another,
    even if the policy would give a different answer now. Call it outside a transaction.
    """
    already = planned_refund(key)
    if already > 0:
        payments.refund_reservation(reservation, already, key)
        return already
    refund = min(amount, payments.amount_paid(reservation))
    payments.refund_reservation(reservation, refund, key)
    return refund


def release_hold(held: Reservation, status: str = Reservation.Status.CANCELLED) -> bool:
    """Stop a held stay from being paid and free its room, unless the guest has just paid.

    Returns ``False`` when the payment went through, leaving the hold for the webhook to confirm.
    Call it outside a transaction.
    """
    if not payments.cancel_open_payment(held):
        return False
    with transaction.atomic():
        locked = lock_reservation(held)
        if locked.status == Reservation.Status.HELD:
            locked.status = status
            locked.save(update_fields=["status", "updated_at"])
    return True


def cancel_key(reservation: Reservation) -> str:
    """Return the refund key for cancelling this reservation."""
    return f"cancel-{reservation.pk}"


def refund_for(reservation: Reservation, user, now: datetime) -> Decimal:
    """Return the cancel refund; an Admin cancelling a guest's stay refunds what they paid."""
    paid = payments.amount_paid(reservation)
    refund = refund_for_cancellation(
        reservation.status, paid, reservation.check_in, reservation.refund_deadline, now
    )
    if has_role(user, Role.ADMIN) and reservation.guest_id != user.pk:
        return paid
    return refund


def paid_by_reservation(reservations: Iterable[Reservation]) -> dict[int, Decimal]:
    """Return what payments' ``amount_paid`` gives for each reservation, without a query for each.

    The links are followed one upgrade back at a time for every reservation together.
    """
    replaces = {reservation.pk: reservation.replaces_id for reservation in reservations}
    wanted = list(replaces)
    while missing := set(replaces.values()) - replaces.keys() - {None}:
        replaces.update(dict.fromkeys(missing))
        originals = Reservation.objects.filter(pk__in=missing)
        replaces.update(originals.values_list("pk", "replaces_id"))
    returned = Sum("refunds__amount", filter=~Q(refunds__status=Refund.Status.FAILED))
    succeeded = Payment.objects.filter(
        reservation__in=list(replaces), status=Payment.Status.SUCCEEDED
    )
    net = dict.fromkeys(replaces, ZERO)
    for payment in succeeded.annotate(returned=returned):
        net[payment.reservation_id] += payment.amount - (payment.returned or ZERO)
    paid = {}
    for pk in wanted:
        chain = []
        current = pk
        while current is not None and current not in chain:
            chain.append(current)
            current = replaces[current]
        paid[pk] = sum((net[link] for link in chain), ZERO)
    return paid


def refunds_if_cancelled(reservations: list[Reservation], now: datetime) -> dict[int, Decimal]:
    """Return what the guest would get back by cancelling each reservation now.

    A cancel that failed at Stripe is finished for its first amount, so that amount is shown.
    """
    paid = paid_by_reservation(reservations)
    keys = [cancel_key(reservation) for reservation in reservations]
    started = Refund.objects.filter(idempotency_key__in=keys).exclude(status=Refund.Status.FAILED)
    planned = dict(started.values_list("idempotency_key").annotate(total=Sum("amount")))
    refunds = {}
    for reservation in reservations:
        try:
            refund = refund_for_cancellation(
                reservation.status,
                paid[reservation.pk],
                reservation.check_in,
                reservation.refund_deadline,
                now,
            )
        except CancellationNotAllowed:
            refunds[reservation.pk] = ZERO
        else:
            refunds[reservation.pk] = planned.get(cancel_key(reservation), refund)
    return refunds


def cancel_reservation(
    reservation: Reservation, user, now: datetime
) -> tuple[Reservation, Decimal]:
    """Release held upgrades, refund and cancel, returning the cancelled stay and the refund.

    Call it outside a transaction. Raises ``CancellationNotAllowed`` before moving any money if
    the policy doesn't allow the cancel, or if a held upgrade has just been paid for. The refund
    uses a fixed key, so a cancel that fails at Stripe can be tried again without refunding twice,
    and the retry refunds what the first try planned.
    """
    with transaction.atomic():
        current = lock_reservation(reservation)
        refund = refund_for(current, user, now)
    if current.status == Reservation.Status.HELD:
        # A hold hasn't been paid for, so there is nothing to refund.
        if not release_hold(current):
            raise CancellationNotAllowed("This stay has just been paid for. Please refresh.")
        current.refresh_from_db()
        return current, ZERO
    for upgrade in current.upgrades.filter(status=Reservation.Status.HELD):
        if not release_hold(upgrade):
            raise CancellationNotAllowed("Your change has just been paid for. Please refresh.")
    key = cancel_key(current)
    planned = planned_refund(key) > 0
    refunded = issue_refund(current, refund, key) if refund > 0 or planned else ZERO
    with transaction.atomic():
        current = lock_reservation(current)
        refund_for(current, user, now)
        current.status = Reservation.Status.CANCELLED
        current.save(update_fields=["status", "updated_at"])
    return current, refunded

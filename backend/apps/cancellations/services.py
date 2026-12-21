"""Cancelling a reservation: work out the refund, pay it back and release any held upgrade."""

from datetime import datetime
from decimal import Decimal

from apps.accounts.roles import Role, has_role
from apps.cancellations.policy import refund_for_cancellation
from apps.reservations.models import Reservation
from apps.reservations.serializers import amount_paid


def issue_refund(reservation: Reservation, amount: Decimal) -> None:
    """Refund the guest's payment; does nothing until payments (#7) connects it to Stripe."""


def refund_for(reservation: Reservation, user, now: datetime) -> Decimal:
    """Return the cancel refund; an Admin cancelling a guest's stay refunds what they paid."""
    paid = amount_paid(reservation)
    refund = refund_for_cancellation(
        reservation.status, paid, reservation.check_in, reservation.refund_deadline, now
    )
    if has_role(user, Role.ADMIN) and reservation.guest_id != user.pk:
        return paid
    return refund


def cancel_reservation(reservation: Reservation, user, now: datetime) -> Decimal:
    """Refund, cancel and release held upgrades, returning the refund.

    Call it inside a transaction with the reservation locked. Raises ``CancellationNotAllowed``
    before changing anything if the policy no longer allows the cancel.
    """
    refund = refund_for(reservation, user, now)
    if refund > 0:
        issue_refund(reservation, refund)
    reservation.status = Reservation.Status.CANCELLED
    reservation.save(update_fields=["status", "updated_at"])
    reservation.upgrades.filter(status=Reservation.Status.HELD).update(
        status=Reservation.Status.CANCELLED
    )
    return refund

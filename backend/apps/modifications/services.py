"""Pricing a change to a reservation, checking a room is free for it and confirming it."""

import logging
from collections.abc import Container, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Sum
from django.utils import timezone
from psycopg.errors import DeadlockDetected, ExclusionViolation

from apps.cancellations import services as refunds
from apps.catalog.models import Room, RoomType
from apps.catalog.pricing import stay_price
from apps.modifications.policy import (
    ModificationNotAllowed,
    carried_refund_deadline,
    ensure_modifiable,
    price_difference,
    validate_stay,
)
from apps.payments import services as payments
from apps.payments.exceptions import GatewayError, PaymentError
from apps.payments.models import Payment, Refund
from apps.payments.services import PaymentStart
from apps.reservations.availability import free_rooms
from apps.reservations.models import Reservation

logger = logging.getLogger(__name__)
ZERO = Decimal("0.00")
# Refund keys this app and cancellations use, so their pending refunds can be sent again.
OUR_REFUND_KEYS = ("change-", "cancel-", "upgrade-")
# How long a dearer change is held for payment, the same as a new booking's hold.
HOLD_TIME = timedelta(minutes=15)


class CapacityExceeded(Exception):
    """Raised when the chosen room type can't fit the guest count."""


class RoomUnavailable(Exception):
    """Raised when no room of the chosen type is free for the new stay any more."""


class UpgradePending(Exception):
    """Raised when the reservation already has an upgrade waiting for payment."""


@dataclass(frozen=True)
class ChangeQuote:
    """What the new stay costs and what the guest pays (positive) or gets back (negative)."""

    paid: Decimal
    new_total: Decimal
    difference: Decimal


def ensure_can_change(
    reservation: Reservation, now: datetime, started_cancels: Container[int] | None = None
) -> None:
    """Raise ``ModificationNotAllowed`` if the policy refuses a change or a cancel has started.

    A list passes the ids in ``started_cancels`` so they aren't looked up for each reservation.
    """
    ensure_modifiable(reservation.status, reservation.check_in, now)
    if started_cancels is None:
        started_cancels = refunds.started_cancels([reservation])
    if reservation.pk in started_cancels:
        raise ModificationNotAllowed(
            "You've started cancelling this stay. Finish cancelling it in My reservations."
        )


def validate_new_stay(check_in: date, check_out: date, guests: int, now: datetime) -> None:
    """Raise ``InvalidStay`` if the new dates or guest count aren't valid as of ``now``."""
    today = timezone.localtime(now, timezone.get_default_timezone()).date()
    # Capacity is checked per room type when quoting, so it isn't an error here.
    validate_stay(check_in, check_out, guests, capacity=guests, today=today)


def paid_for_stay(reservation: Reservation) -> Decimal:
    """Return what the guest has paid towards this stay's price.

    A change lowers the price before its refund is recorded, so anything paid over the price is
    left out. Otherwise a second change made in between would refund the same money again.
    """
    return min(payments.amount_paid(reservation), reservation.total_price)


def quote_change(
    reservation: Reservation,
    room_type: RoomType,
    check_in: date,
    check_out: date,
    guests: int,
    now: datetime,
) -> ChangeQuote | None:
    """Return the price of changing to this room type and stay, or None if it can't be done.

    A costlier change is held as a new reservation that can't overlap the current one, so the
    current stay keeps blocking its own room; otherwise it doesn't block it.
    """
    if guests > room_type.max_guests:
        return None
    new_total = stay_price(room_type, check_in, check_out)
    paid = paid_for_stay(reservation)
    difference = price_difference(paid, new_total, reservation.refund_deadline, now)
    ignoring = None if difference > 0 else reservation
    if not free_rooms(room_type, check_in, check_out, ignoring=ignoring).exists():
        return None
    return ChangeQuote(paid, new_total, difference)


@dataclass(frozen=True)
class ChangeResult:
    """A change made in place with its refund, or a held upgrade waiting for its payment."""

    reservation: Reservation
    refund: Decimal = ZERO
    upgrade: Reservation | None = None
    payment: PaymentStart | None = None
    refund_pending: bool = False


def change_reservation(
    reservation: Reservation,
    room_type: RoomType,
    check_in: date,
    check_out: date,
    guests: int,
    now: datetime,
) -> ChangeResult:
    """Change a reservation, or hold the new stay for payment when it costs more.

    Call it outside a transaction. Price and availability are checked again as of ``now`` with
    the reservation locked, and it raises before changing anything. A same-price or cheaper
    change is made in place and the difference refunded; if Stripe fails then, the change stands
    and the refund is left pending for ``retry_pending_refunds``. A dearer one is held as a new
    reservation linked to this one, which stays as it is until the payment succeeds.
    """
    release_expired_upgrades(now)
    with transaction.atomic():
        current = refunds.lock_reservation(reservation)
        quote = checked_quote(current, room_type, check_in, check_out, guests, now)
        if quote.difference > 0:
            upgrade = hold_upgrade(current, room_type, check_in, check_out, guests, quote)
        else:
            refund = change_in_place(current, room_type, check_in, check_out, guests, quote)
    if quote.difference > 0:
        return ChangeResult(current, upgrade=upgrade, payment=start_payment(upgrade))
    if refund > 0:
        key = f"change-{current.pk}-{current.updated_at.timestamp()}"
        try:
            refund = refunds.issue_refund(current, refund, key)
        except GatewayError:
            logger.warning("Refund %s for reservation %s is pending a retry.", key, current.pk)
            return ChangeResult(current, refund, refund_pending=True)
    return ChangeResult(current, refund)


def release_expired_upgrades(now: datetime | None = None) -> int:
    """Expire held upgrades whose time ran out, cancelling their payments, and return how many.

    An upgrade that was paid at the last moment is left for the webhook to confirm, and one
    Stripe can't be reached about is left for the next run.
    """
    expired = Reservation.objects.filter(
        status=Reservation.Status.HELD,
        replaces__isnull=False,
        hold_expires_at__lte=now or timezone.now(),
    )
    released = 0
    for upgrade in expired:
        try:
            if refunds.release_hold(upgrade, Reservation.Status.EXPIRED):
                released += 1
        except GatewayError:
            logger.warning("Couldn't release expired upgrade %s yet.", upgrade.pk)
    return released


def retry_pending_refunds() -> int:
    """Send again the refunds our keys left pending after Stripe failed, returning how many.

    Each key is retried for the amount first planned, so nothing is refunded twice. Stays whose
    cancel has now been refunded are cancelled too.
    """
    unsent = Refund.objects.filter(status=Refund.Status.PENDING, stripe_refund_id="")
    keys = set(unsent.values_list("idempotency_key", flat=True))
    sent = 0
    for key in sorted(keys):
        if not key.startswith(OUR_REFUND_KEYS):
            continue
        reservation = Reservation.objects.get(pk=int(key.split("-")[1]))
        try:
            payments.refund_reservation(reservation, refunds.planned_refund(key), key)
        except PaymentError as error:
            logger.warning("Refund %s is still pending: %s", key, error)
            continue
        sent += 1
    refunds.finish_refunded_cancels()
    return sent


def checked_quote(
    reservation: Reservation,
    room_type: RoomType,
    check_in: date,
    check_out: date,
    guests: int,
    now: datetime,
) -> ChangeQuote:
    """Run every check on a change and return its price, raising if it can't be made."""
    ensure_can_change(reservation, now)
    if reservation.upgrades.filter(status=Reservation.Status.HELD).exists():
        raise UpgradePending("You already have a change waiting for payment.")
    validate_new_stay(check_in, check_out, guests, now)
    if guests > room_type.max_guests:
        raise CapacityExceeded(f"This room type holds at most {room_type.max_guests} guests.")
    quote = quote_change(reservation, room_type, check_in, check_out, guests, now)
    if quote is None:
        raise RoomUnavailable("That room was just booked for your dates.")
    return quote


def change_in_place(
    reservation: Reservation,
    room_type: RoomType,
    check_in: date,
    check_out: date,
    guests: int,
    quote: ChangeQuote,
) -> Decimal:
    """Move the locked reservation to the new stay and return the refund it's owed."""
    rooms = free_rooms(room_type, check_in, check_out, ignoring=reservation)
    room = rooms.filter(pk=reservation.room_id).first() or first_room(rooms)
    reservation.room = room
    reservation.check_in = check_in
    reservation.check_out = check_out
    reservation.num_guests = guests
    # What the guest has paid: lower only when the difference is refunded.
    reservation.total_price = quote.paid + quote.difference
    reservation.refund_deadline = carried_refund_deadline(reservation.refund_deadline, check_in)
    with room_still_free():
        reservation.save()
    return -quote.difference


def hold_upgrade(
    reservation: Reservation,
    room_type: RoomType,
    check_in: date,
    check_out: date,
    guests: int,
    quote: ChangeQuote,
) -> Reservation:
    """Hold the new stay as a reservation that replaces this one once it's paid for."""
    upgrade = Reservation(
        guest=reservation.guest,
        room=first_room(free_rooms(room_type, check_in, check_out)),
        check_in=check_in,
        check_out=check_out,
        num_guests=guests,
        status=Reservation.Status.HELD,
        hold_expires_at=timezone.now() + HOLD_TIME,
        total_price=quote.new_total,
        replaces=reservation,
        refund_deadline=carried_refund_deadline(reservation.refund_deadline, check_in),
    )
    with room_still_free():
        upgrade.save()
    return upgrade


def start_payment(upgrade: Reservation) -> PaymentStart:
    """Start paying for a held upgrade, releasing the hold if payments can't start."""
    try:
        return payments.create_payment_intent(upgrade)
    except PaymentError:
        refunds.release_hold(upgrade)
        raise


def complete_upgrade(upgrade: Reservation) -> bool:
    """Swap a paid upgrade in for its original. Payments' webhook calls this once Stripe confirms.

    Returns ``True`` once the upgrade is confirmed and the original cancelled. If the original was
    cancelled first, or its cancel has started refunding it, the upgrade is cancelled and its
    payment refunded, and it returns ``False``. Safe to call again for the same upgrade. Call it
    outside a transaction.
    """
    with transaction.atomic():
        pair = Reservation.objects.select_for_update().filter(
            pk__in=[upgrade.pk, upgrade.replaces_id]
        )
        locked = {reservation.pk: reservation for reservation in pair.order_by("pk")}
        current, original = locked[upgrade.pk], locked.get(upgrade.replaces_id)
        original_kept = original is not None and original.status == Reservation.Status.CONFIRMED
        if original_kept and refunds.planned_refund(refunds.cancel_key(original)) > 0:
            # The original's cancel has started refunding it, so it counts as cancelled.
            original_kept = False
        if current.status == Reservation.Status.CONFIRMED or (
            current.status == Reservation.Status.HELD and original_kept
        ):
            if original_kept:
                original.status = Reservation.Status.CANCELLED
                original.save(update_fields=["status", "updated_at"])
            current.status = Reservation.Status.CONFIRMED
            current.save(update_fields=["status", "updated_at"])
            return True
        if current.status == Reservation.Status.HELD:
            current.status = Reservation.Status.CANCELLED
            current.save(update_fields=["status", "updated_at"])
    paid = current.payments.filter(status=Payment.Status.SUCCEEDED)
    amount = paid.aggregate(total=Sum("amount"))["total"] or ZERO
    refunds.issue_refund(current, amount, f"upgrade-{current.pk}")
    return False


def first_room(rooms) -> Room:
    """Return the lowest-numbered free room, or raise ``RoomUnavailable`` if none is left."""
    room = rooms.select_related("room_type").order_by("number").first()
    if room is None:
        raise RoomUnavailable("That room was just booked for your dates.")
    return room


@contextmanager
def room_still_free() -> Iterator[None]:
    """Turn the database refusing an overlapping stay into ``RoomUnavailable``.

    Two changes onto one room at once wait on each other in the no-overlap constraint, so Postgres
    may report the loser as a deadlock instead. Either way its change is rolled back.
    """
    try:
        with transaction.atomic():
            yield
    except (IntegrityError, OperationalError) as error:
        if not isinstance(error.__cause__, ExclusionViolation | DeadlockDetected):
            raise
        raise RoomUnavailable("That room was just booked for your dates.") from None

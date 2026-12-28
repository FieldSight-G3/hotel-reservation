from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.cancellations import services
from apps.payments.models import Refund
from apps.payments.tests.conftest import pay
from apps.reservations.hotel_time import hotel_today
from apps.reservations.models import Reservation
from apps.reservations.tests.conftest import make_reservation, make_room, make_room_type

pytestmark = pytest.mark.django_db


def days(n):
    return hotel_today() + timedelta(days=n)


def booked(guest, room, check_in, check_out, **fields):
    values = {
        "guest": guest,
        "status": "confirmed",
        "hold_expires_at": None,
        "num_guests": 2,
        "total_price": Decimal("300.00"),
    }
    values.update(fields)
    return make_reservation(room, check_in, check_out, **values)


def paid(guest, room, check_in, check_out):
    """Book and pay for a stay through payments, as a guest's booking would."""
    hold = booked(guest, room, check_in, check_out, status="held", hold_expires_at=soon())
    pay(hold)
    return hold


def soon():
    return timezone.now() + timedelta(minutes=15)


def change(client, reservation, room_type, check_in, check_out, guests=2):
    body = {"room_type_id": room_type.id, "check_in": str(check_in), "check_out": str(check_out)}
    return client.patch(
        f"/api/reservations/{reservation.id}/", {**body, "guests": guests}, format="json"
    )


@pytest.fixture
def signed_in(api_client, guest):
    api_client.force_authenticate(guest)
    return api_client


@pytest.fixture
def refunds(monkeypatch):
    """Record the refunds the endpoint issues instead of calling payments."""
    issued = []
    monkeypatch.setattr(
        services, "issue_refund", lambda reservation, amount, key: issued.append(amount) or amount
    )
    return issued


@pytest.fixture
def standard():
    return make_room_type(name="Standard", max_guests=2, nightly_price=Decimal("100.00"))


def test_another_guests_reservation_is_a_404_and_anonymous_a_401(api_client, make_user, standard):
    reservation = booked(make_user("owner@example.com"), make_room(standard), days(10), days(13))
    assert change(api_client, reservation, standard, days(11), days(14)).status_code == 401
    api_client.force_authenticate(make_user("other@example.com"))
    assert change(api_client, reservation, standard, days(11), days(14)).status_code == 404


def test_a_same_price_change_moves_the_stay_in_place(signed_in, guest, standard, refunds):
    room = make_room(standard)
    reservation = paid(guest, room, days(10), days(13))
    response = change(signed_in, reservation, standard, days(11), days(14))
    assert response.status_code == 200
    assert (response.json()["result"], response.json()["refund"]) == ("changed", "0.00")
    reservation.refresh_from_db()
    assert (reservation.room, reservation.check_in, reservation.check_out) == (
        room,
        days(11),
        days(14),
    )
    assert reservation.total_price == Decimal("300.00")
    assert refunds == []


def test_a_cheaper_change_refunds_the_difference(signed_in, guest, standard, refunds):
    reservation = paid(guest, make_room(standard), days(10), days(13))
    old_deadline = reservation.refund_deadline
    response = change(signed_in, reservation, standard, days(10), days(12))
    assert response.status_code == 200
    assert response.json()["refund"] == "100.00"
    assert refunds == [Decimal("100.00")]
    reservation.refresh_from_db()
    assert reservation.total_price == Decimal("200.00")
    assert reservation.refund_deadline <= old_deadline


def test_a_cancelled_stay_cannot_be_changed(signed_in, guest, standard, refunds):
    reservation = booked(guest, make_room(standard), days(10), days(13), status="cancelled")
    response = change(signed_in, reservation, standard, days(11), days(14))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "modification_not_allowed"
    assert Reservation.objects.get(pk=reservation.pk).check_in == days(10)


def test_a_cheaper_change_refunds_the_guests_payment(signed_in, guest, standard, payment_gateway):
    reservation = paid(guest, make_room(standard), days(10), days(13))
    response = change(signed_in, reservation, standard, days(10), days(12))
    assert response.json()["refund"] == "100.00"
    refund = Refund.objects.get(payment__reservation=reservation)
    assert (refund.amount, refund.status) == (Decimal("100.00"), "succeeded")
    assert [amount for _, amount in payment_gateway.refunds] == [Decimal("100.00")]


def test_a_cheaper_change_stands_when_stripe_fails_and_its_refund_waits(
    signed_in, guest, standard, payment_gateway
):
    reservation = paid(guest, make_room(standard), days(10), days(13))
    payment_gateway.is_down = True
    response = change(signed_in, reservation, standard, days(10), days(12))
    body = response.json()
    assert (response.status_code, body["refund"], body["refund_pending"]) == (200, "100.00", True)
    reservation.refresh_from_db()
    assert reservation.check_out == days(12)
    assert Refund.objects.get().status == "pending"


def quoted(client, reservation, room_type, check_in, check_out):
    """Return the difference modify-options shows for this room type."""
    stay = {"check_in": str(check_in), "check_out": str(check_out), "guests": 2}
    options = client.get(f"/api/reservations/{reservation.id}/modify-options/", stay).json()
    return next(o["difference"] for o in options if o["room_type_id"] == room_type.id)


@pytest.mark.parametrize("already_paid, due", [("0.00", "200.00"), ("50.00", "150.00")])
def test_a_change_to_an_unpaid_stay_charges_what_was_quoted(
    signed_in, guest, standard, already_paid, due
):
    make_room(standard)
    if Decimal(already_paid):
        # Paid 50 while that was the price, then the price was put up to 300.
        soon_held = {"status": "held", "hold_expires_at": soon()}
        price = {"total_price": Decimal(already_paid)}
        room = make_room(standard)
        reservation = booked(guest, room, days(10), days(13), **soon_held, **price)
        pay(reservation)
        reservation.total_price = Decimal("300.00")
        reservation.save()
    else:
        reservation = booked(guest, make_room(standard), days(10), days(13))
    assert quoted(signed_in, reservation, standard, days(10), days(12)) == due
    response = change(signed_in, reservation, standard, days(10), days(12))
    assert (response.status_code, response.json()["upgrade"]["amount_due"]) == (201, due)
    assert not Refund.objects.exists()


def test_a_change_before_the_last_refund_is_recorded_does_not_refund_it_again(
    signed_in, guest, standard, refunds
):
    reservation = paid(guest, make_room(standard), days(10), days(13))
    change(signed_in, reservation, standard, days(10), days(12))
    # The stubbed refund leaves no record, like a second click that lands before it's saved.
    response = change(signed_in, reservation, standard, days(10), days(12))
    assert response.json()["refund"] == "0.00"
    assert refunds == [Decimal("100.00")]


def test_a_dearer_change_holds_the_new_stay_and_starts_its_payment(signed_in, guest, standard):
    suite = make_room_type(name="Suite", max_guests=2, nightly_price=Decimal("200.00"))
    room = make_room(suite)
    reservation = paid(guest, make_room(standard), days(10), days(13))
    response = change(signed_in, reservation, suite, days(10), days(13))
    assert response.status_code == 201
    body = response.json()
    assert body["result"] == "payment_required"
    upgrade = Reservation.objects.get(pk=body["upgrade"]["id"])
    assert body["upgrade"]["amount_due"] == "300.00"
    assert body["upgrade"]["client_secret"]
    assert (upgrade.status, upgrade.room, upgrade.replaces) == ("held", room, reservation)
    assert upgrade.payments.get().amount == Decimal("300.00")
    reservation.refresh_from_db()
    assert (reservation.status, reservation.total_price) == ("confirmed", Decimal("300.00"))


def test_only_one_upgrade_can_wait_for_payment(signed_in, guest, standard):
    suite = make_room_type(name="Suite", max_guests=2, nightly_price=Decimal("200.00"))
    make_room(suite)
    make_room(suite)
    reservation = paid(guest, make_room(standard), days(10), days(13))
    assert change(signed_in, reservation, suite, days(10), days(13)).status_code == 201
    response = change(signed_in, reservation, suite, days(10), days(13))
    assert (response.status_code, response.json()["error"]["code"]) == (409, "upgrade_pending")


def test_cancelling_the_original_releases_the_upgrade_and_its_payment(signed_in, guest, standard):
    suite = make_room_type(name="Suite", max_guests=2, nightly_price=Decimal("200.00"))
    make_room(suite)
    reservation = paid(guest, make_room(standard), days(10), days(13))
    upgrade_id = change(signed_in, reservation, suite, days(10), days(13)).json()["upgrade"]["id"]
    response = signed_in.post(f"/api/reservations/{reservation.id}/cancel/")
    assert (response.status_code, response.json()["refund"]) == (200, "300.00")
    upgrade = Reservation.objects.get(pk=upgrade_id)
    assert (upgrade.status, upgrade.payments.get().status) == ("cancelled", "cancelled")


def test_cancelling_the_upgrade_hold_keeps_the_original(signed_in, guest, standard):
    suite = make_room_type(name="Suite", max_guests=2, nightly_price=Decimal("200.00"))
    make_room(suite)
    reservation = paid(guest, make_room(standard), days(10), days(13))
    upgrade_id = change(signed_in, reservation, suite, days(10), days(13)).json()["upgrade"]["id"]
    response = signed_in.post(f"/api/reservations/{upgrade_id}/cancel/")
    assert (response.status_code, response.json()["refund"]) == (200, "0.00")
    assert Reservation.objects.get(pk=upgrade_id).status == "cancelled"
    assert Reservation.objects.get(pk=reservation.id).status == "confirmed"

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.cancellations import services
from apps.payments.tests.conftest import pay
from apps.reservations import views
from apps.reservations.hotel_time import hotel_today
from apps.reservations.tests.conftest import make_reservation, make_room

pytestmark = pytest.mark.django_db


def days(n):
    return hotel_today() + timedelta(days=n)


def stay(guest, check_in, check_out, **fields):
    values = {"guest": guest, "status": "confirmed", "hold_expires_at": None}
    values.update(fields)
    return make_reservation(make_room(), check_in, check_out, **values)


def paid_stay(guest, check_in, check_out, **fields):
    """Book a stay and pay its total through payments."""
    soon = timezone.now() + timedelta(minutes=15)
    held = stay(guest, check_in, check_out, status="held", hold_expires_at=soon, **fields)
    pay(held)
    return held


def cancel_url(reservation_id):
    return f"/api/reservations/{reservation_id}/cancel/"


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


def pin_now(monkeypatch, moment):
    monkeypatch.setattr(views, "current_time", lambda: moment)


def test_cancelling_before_the_deadline_refunds_everything(signed_in, guest, refunds):
    reservation = paid_stay(guest, days(10), days(13), total_price=Decimal("540.00"))
    response = signed_in.post(cancel_url(reservation.id))
    assert response.status_code == 200
    body = response.json()
    assert (body["id"], body["status"], body["refund"]) == (reservation.id, "cancelled", "540.00")
    assert body["can_cancel"] is False
    assert refunds == [Decimal("540.00")]
    reservation.refresh_from_db()
    assert reservation.status == "cancelled"


def test_cancelling_after_the_deadline_refunds_nothing(signed_in, guest, refunds, monkeypatch):
    reservation = paid_stay(guest, days(10), days(13), total_price=Decimal("540.00"))
    pin_now(monkeypatch, reservation.refund_deadline + timedelta(seconds=1))
    response = signed_in.post(cancel_url(reservation.id))
    assert (response.status_code, response.json()["refund"]) == (200, "0.00")
    assert refunds == []


def test_releasing_a_held_stay_refunds_nothing(signed_in, guest, refunds):
    held = stay(guest, days(10), days(13), status="held", hold_expires_at=timezone.now())
    response = signed_in.post(cancel_url(held.id))
    assert (response.status_code, response.json()["status"]) == (200, "cancelled")
    assert response.json()["refund"] == "0.00"
    assert refunds == []


def test_cancelling_releases_the_pending_upgrade_hold(signed_in, guest, refunds):
    original = stay(guest, days(10), days(13))
    upgrade = stay(
        guest, days(10), days(14), status="held", hold_expires_at=timezone.now(), replaces=original
    )
    signed_in.post(cancel_url(original.id))
    upgrade.refresh_from_db()
    assert upgrade.status == "cancelled"


def test_cancelling_a_held_upgrade_refunds_nothing_and_keeps_the_original(
    signed_in, guest, refunds
):
    original = stay(guest, days(10), days(13))
    upgrade = stay(
        guest, days(10), days(14), status="held", hold_expires_at=timezone.now(), replaces=original
    )
    response = signed_in.post(cancel_url(upgrade.id))
    assert (response.json()["status"], response.json()["refund"]) == ("cancelled", "0.00")
    assert refunds == []
    original.refresh_from_db()
    assert original.status == "confirmed"


def test_after_check_in_time_or_once_cancelled_is_a_409(signed_in, guest, monkeypatch):
    started = stay(guest, days(10), days(13))
    cancelled = stay(guest, days(10), days(13), status="cancelled")
    pin_now(monkeypatch, started.refund_deadline + timedelta(hours=48))
    for reservation in (started, cancelled):
        response = signed_in.post(cancel_url(reservation.id))
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "cancellation_not_allowed"
    started.refresh_from_db()
    assert started.status == "confirmed"


def test_another_guests_or_a_missing_reservation_is_a_404(signed_in, make_user):
    theirs = stay(make_user("other@example.com"), days(10), days(12))
    for reservation_id in (theirs.id, 999999):
        response = signed_in.post(cancel_url(reservation_id))
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"
    theirs.refresh_from_db()
    assert theirs.status == "confirmed"


def test_an_admin_can_cancel_a_guests_reservation(api_client, admin_user, guest, refunds):
    reservation = stay(guest, days(10), days(12))
    api_client.force_authenticate(admin_user)
    assert api_client.post(cancel_url(reservation.id)).json()["status"] == "cancelled"


def test_an_admin_cancelling_a_guests_stay_after_the_deadline_refunds_everything(
    api_client, admin_user, guest, refunds, monkeypatch
):
    reservation = paid_stay(guest, days(10), days(13), total_price=Decimal("540.00"))
    pin_now(monkeypatch, reservation.refund_deadline + timedelta(seconds=1))
    api_client.force_authenticate(admin_user)
    response = api_client.post(cancel_url(reservation.id))
    assert (response.status_code, response.json()["refund"]) == (200, "540.00")
    assert refunds == [Decimal("540.00")]


def test_an_admin_cancelling_their_own_stay_after_the_deadline_refunds_nothing(
    api_client, admin_user, refunds, monkeypatch
):
    reservation = paid_stay(admin_user, days(10), days(13), total_price=Decimal("540.00"))
    pin_now(monkeypatch, reservation.refund_deadline + timedelta(seconds=1))
    api_client.force_authenticate(admin_user)
    response = api_client.post(cancel_url(reservation.id))
    assert (response.status_code, response.json()["refund"]) == (200, "0.00")
    assert refunds == []


def test_anonymous_is_refused(api_client, guest):
    reservation = stay(guest, days(10), days(12))
    response = api_client.post(cancel_url(reservation.id))
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"

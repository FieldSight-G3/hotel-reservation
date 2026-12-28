from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.payments.tests.conftest import pay
from apps.reservations import views
from apps.reservations.hotel_time import hotel_today, normal_refund_deadline
from apps.reservations.models import Reservation
from apps.reservations.tests.conftest import make_reservation, make_room, make_room_type

pytestmark = pytest.mark.django_db

CONFIRMED = Reservation.Status.CONFIRMED
LIST_URL = "/api/me/reservations/"


def days(n):
    return hotel_today() + timedelta(days=n)


def stay(guest, check_in, check_out, room=None, **fields):
    values = {"guest": guest, "status": CONFIRMED, "hold_expires_at": None}
    values.update(fields)
    return make_reservation(room or make_room(), check_in, check_out, **values)


def paid_stay(guest, check_in, check_out, **fields):
    """Book a stay and pay its total through payments."""
    soon = timezone.now() + timedelta(minutes=15)
    held = stay(guest, check_in, check_out, status="held", hold_expires_at=soon, **fields)
    pay(held)
    return held


def upgrade_stay(original, total):
    """Replace a paid stay with a dearer one for the same nights and pay the difference."""
    nights = (original.check_in, original.check_out)
    upgraded = paid_stay(original.guest, *nights, total_price=Decimal(total), replaces=original)
    original.status = "cancelled"
    original.save()
    return upgraded


def ids(response):
    return [reservation["id"] for reservation in response.json()]


@pytest.fixture
def signed_in(api_client, guest):
    api_client.force_authenticate(guest)
    return api_client


def pin_now(monkeypatch, moment):
    monkeypatch.setattr(views, "current_time", lambda: moment)


class TestList:
    def test_upcoming_is_active_stays_not_checked_out_soonest_first(self, signed_in, guest):
        later = stay(guest, days(20), days(22))
        checking_out_today = stay(guest, days(-2), days(0))
        held = stay(guest, days(5), days(6), status="held", hold_expires_at=timezone.now())
        stay(guest, days(8), days(9), status="cancelled")
        stay(guest, days(-5), days(-3))
        response = signed_in.get(LIST_URL, {"when": "upcoming"})
        assert response.status_code == 200
        assert ids(response) == [checking_out_today.id, held.id, later.id]

    def test_past_is_everything_else_most_recent_first(self, signed_in, guest):
        stay(guest, days(20), days(22))
        old = stay(guest, days(-30), days(-28))
        recent = stay(guest, days(-5), days(-3))
        cancelled = stay(guest, days(8), days(9), status="cancelled")
        expired = stay(guest, days(3), days(4), status="expired")
        response = signed_in.get(LIST_URL, {"when": "past"})
        assert ids(response) == [cancelled.id, expired.id, recent.id, old.id]

    def test_only_shows_the_guests_own(self, signed_in, guest, make_user):
        mine = stay(guest, days(10), days(12))
        stay(make_user("other@example.com"), days(10), days(12))
        assert ids(signed_in.get(LIST_URL, {"when": "upcoming"})) == [mine.id]

    @pytest.mark.parametrize("query", [{}, {"when": "soon"}])
    def test_a_missing_or_unknown_when_is_a_400(self, signed_in, query):
        response = signed_in.get(LIST_URL, query)
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "validation_error"

    def test_anonymous_is_refused(self, api_client):
        response = api_client.get(LIST_URL, {"when": "upcoming"})
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "not_authenticated"

    def test_reads_rooms_without_a_query_per_reservation(self, signed_in, guest):
        for n in range(5):
            stay(guest, days(10 + n * 3), days(11 + n * 3))
        with CaptureQueriesContext(connection) as queries:
            response = signed_in.get(LIST_URL, {"when": "upcoming"})
        assert len(response.json()) == 5
        reservation_queries = [q for q in queries if "reservations_reservation" in q["sql"]]
        assert len(reservation_queries) == 1

    def test_reads_refunds_without_a_query_per_reservation(self, signed_in, guest):
        def upgraded_stay(n):
            original = paid_stay(guest, days(n), days(n + 1))
            upgrade_stay(original, "160.00")

        def count_queries():
            with CaptureQueriesContext(connection) as queries:
                response = signed_in.get(LIST_URL, {"when": "upcoming"})
            refunds = {reservation["refund_if_cancelled"] for reservation in response.json()}
            assert refunds == {"160.00"}
            return len(queries)

        upgraded_stay(10)
        count_queries()  # The first request also looks up the guest's role.
        for_one = count_queries()
        for n in range(20, 40, 5):
            upgraded_stay(n)
        assert count_queries() == for_one


class TestReservationObject:
    def test_has_the_contract_fields(self, signed_in, guest):
        room = make_room(make_room_type(name="Deluxe King"), number="204")
        reservation = paid_stay(
            guest, days(10), days(13), room=room, num_guests=2, total_price=Decimal("540.00")
        )
        body = signed_in.get(f"{LIST_URL}{reservation.id}/").json()
        deadline = normal_refund_deadline(days(10))
        assert body == {
            "id": reservation.id,
            "room_type_id": room.room_type_id,
            "room_type_name": "Deluxe King",
            "room_number": "204",
            "check_in": days(10).isoformat(),
            "check_out": days(13).isoformat(),
            "num_guests": 2,
            "total_price": "540.00",
            "status": "confirmed",
            "refund_deadline": timezone.localtime(deadline).isoformat(),
            "hold_expires_at": timezone.localtime(reservation.hold_expires_at).isoformat(),
            "can_cancel": True,
            "refund_if_cancelled": "540.00",
            "can_modify": True,
        }

    @pytest.mark.parametrize(
        "offset, can_cancel, refund, can_modify",
        [
            (timedelta(seconds=-1), True, "540.00", True),
            (timedelta(0), True, "540.00", True),
            (timedelta(seconds=1), True, "0.00", True),
            (timedelta(hours=48), False, "0.00", False),
        ],
    )
    def test_cancel_and_change_around_the_refund_deadline(
        self, signed_in, guest, monkeypatch, offset, can_cancel, refund, can_modify
    ):
        reservation = paid_stay(guest, days(10), days(13), total_price=Decimal("540.00"))
        pin_now(monkeypatch, reservation.refund_deadline + offset)
        body = signed_in.get(f"{LIST_URL}{reservation.id}/").json()
        assert body["can_cancel"] is can_cancel
        assert body["refund_if_cancelled"] == refund
        assert body["can_modify"] is can_modify

    def test_an_unpaid_confirmed_stay_shows_and_gets_no_refund(self, signed_in, guest):
        reservation = stay(guest, days(10), days(13), total_price=Decimal("540.00"))
        body = signed_in.get(f"{LIST_URL}{reservation.id}/").json()
        assert (body["can_cancel"], body["refund_if_cancelled"]) == (True, "0.00")
        cancelled = signed_in.post(f"/api/reservations/{reservation.id}/cancel/").json()
        assert cancelled["refund"] == "0.00"

    def test_an_upgraded_stay_shows_and_gets_both_payments_back(self, signed_in, guest):
        original = paid_stay(guest, days(10), days(13), total_price=Decimal("300.00"))
        upgraded = upgrade_stay(original, "360.00")
        body = signed_in.get(f"{LIST_URL}{upgraded.id}/").json()
        assert body["refund_if_cancelled"] == "360.00"
        cancelled = signed_in.post(f"/api/reservations/{upgraded.id}/cancel/").json()
        assert cancelled["refund"] == "360.00"

    def test_a_held_upgrade_does_not_show_the_originals_money_as_its_refund(self, signed_in, guest):
        original = paid_stay(guest, days(10), days(13), total_price=Decimal("300.00"))
        soon = timezone.now() + timedelta(minutes=15)
        held = stay(
            guest, days(10), days(13), status="held", hold_expires_at=soon, replaces=original
        )
        body = signed_in.get(f"{LIST_URL}{held.id}/").json()
        assert (body["can_cancel"], body["refund_if_cancelled"]) == (True, "0.00")

    def test_a_cancel_that_failed_at_stripe_can_be_finished_but_not_changed(
        self, signed_in, guest, payment_gateway
    ):
        reservation = paid_stay(guest, days(10), days(13), total_price=Decimal("540.00"))
        payment_gateway.is_down = True
        cancel_url = f"/api/reservations/{reservation.id}/cancel/"
        assert signed_in.post(cancel_url).status_code == 502
        payment_gateway.is_down = False
        body = signed_in.get(f"{LIST_URL}{reservation.id}/").json()
        assert (body["refund_if_cancelled"], body["can_modify"]) == ("540.00", False)
        assert signed_in.get(LIST_URL, {"when": "upcoming"}).json() == [body]
        stay_dates = {"check_in": days(11).isoformat(), "check_out": days(14).isoformat()}
        change = {**stay_dates, "guests": 1, "room_type_id": reservation.room.room_type_id}
        url = f"/api/reservations/{reservation.id}/"
        for response in (
            signed_in.get(f"{url}modify-options/", change),
            signed_in.patch(url, change, format="json"),
        ):
            assert response.status_code == 409
            assert response.json()["error"]["code"] == "modification_not_allowed"
            assert "started cancelling" in response.json()["error"]["message"]
        body = signed_in.post(cancel_url).json()
        assert (body["status"], body["refund"]) == ("cancelled", "540.00")

    def test_a_held_stay_can_be_cancelled_but_not_changed(self, signed_in, guest):
        expires = timezone.now() + timedelta(minutes=15)
        reservation = stay(guest, days(10), days(13), status="held", hold_expires_at=expires)
        body = signed_in.get(f"{LIST_URL}{reservation.id}/").json()
        assert datetime.fromisoformat(body["hold_expires_at"]) == expires
        assert body["can_cancel"] is True
        assert body["refund_if_cancelled"] == "0.00"
        assert body["can_modify"] is False

    def test_a_cancelled_stay_has_nothing_to_offer(self, signed_in, guest):
        reservation = stay(guest, days(10), days(13), status="cancelled")
        body = signed_in.get(f"{LIST_URL}{reservation.id}/").json()
        assert (body["can_cancel"], body["refund_if_cancelled"], body["can_modify"]) == (
            False,
            "0.00",
            False,
        )


class TestDetail:
    def test_another_guests_reservation_is_a_404(self, signed_in, make_user):
        theirs = stay(make_user("other@example.com"), days(10), days(12))
        response = signed_in.get(f"{LIST_URL}{theirs.id}/")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"

    def test_a_missing_reservation_is_a_404(self, signed_in):
        assert signed_in.get(f"{LIST_URL}999999/").status_code == 404

    def test_an_admin_also_sees_only_their_own(self, api_client, admin_user, guest):
        theirs = stay(guest, days(10), days(12))
        api_client.force_authenticate(admin_user)
        assert api_client.get(f"{LIST_URL}{theirs.id}/").status_code == 404

    def test_anonymous_is_refused(self, api_client, guest):
        reservation = stay(guest, days(10), days(12))
        assert api_client.get(f"{LIST_URL}{reservation.id}/").status_code == 401

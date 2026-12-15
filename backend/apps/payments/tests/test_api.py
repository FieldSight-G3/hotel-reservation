from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.roles import Role

from .conftest import hold

pytestmark = pytest.mark.django_db

URL = "/api/payments/intents/"


def start(client, reservation_id):
    return client.post(URL, {"reservation_id": reservation_id}, format="json")


def test_guest_starts_paying_for_their_own_hold(api_client, guest, held):
    api_client.force_authenticate(guest)
    response = start(api_client, held.pk)
    assert response.status_code == 200
    body = response.json()
    assert body["amount"] == "300.00"
    assert body["status"] == "requires_payment"
    assert body["client_secret"]
    assert body["hold_expires_at"]


def test_amount_sent_by_the_browser_is_ignored(api_client, guest, held):
    api_client.force_authenticate(guest)
    body = {"reservation_id": held.pk, "amount": "1.00"}
    assert api_client.post(URL, body, format="json").json()["amount"] == "300.00"


def test_signed_out_visitor_is_refused(api_client, held):
    assert start(api_client, held.pk).status_code in (401, 403)


@pytest.mark.parametrize("role", [Role.GUEST, Role.MANAGER])
def test_someone_elses_reservation_looks_missing(api_client, make_user, held, role):
    api_client.force_authenticate(make_user("other@example.com", role))
    response = start(api_client, held.pk)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_admin_can_start_any_payment(api_client, admin_user, held):
    api_client.force_authenticate(admin_user)
    assert start(api_client, held.pk).status_code == 200


def test_expired_hold_returns_a_clear_error(api_client, guest):
    reservation = hold(guest, hold_expires_at=timezone.now() - timedelta(seconds=1))
    api_client.force_authenticate(guest)
    response = start(api_client, reservation.pk)
    assert response.status_code == 409
    assert response.json() == {
        "error": {
            "code": "hold_expired",
            "message": "Your hold has ended. Please check availability again.",
        }
    }


def test_missing_reservation_id_is_a_validation_error(api_client, guest):
    api_client.force_authenticate(guest)
    response = api_client.post(URL, {}, format="json")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"


def test_stripe_outage_returns_a_retryable_error(api_client, guest, held, payment_gateway):
    payment_gateway.is_down = True
    api_client.force_authenticate(guest)
    response = start(api_client, held.pk)
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "payment_unavailable"

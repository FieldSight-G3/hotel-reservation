"""Every API error answers ``{"error": {"code", "message", "fields"?}}`` (issue #4)."""

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

pytestmark = pytest.mark.urls("apps.core.tests.error_urls")


@pytest.fixture
def client():
    return APIClient()


def error_of(response):
    body = response.json()
    assert set(body) == {"error"}, body
    return body["error"]


class TestValidation:
    def test_field_errors_use_dotted_names_and_a_general_message(self, client):
        response = client.post(
            "/api/test/validate/",
            {"guests": 0, "preferences": {"bed": "waterbed"}, "companions": [{}, {"name": "Al"}]},
            format="json",
        )
        assert response.status_code == 400
        error = error_of(response)
        assert error["code"] == "validation_error"
        assert error["message"] == "Please check the highlighted fields."
        assert error["fields"] == {
            "guests": ["Ensure this value is greater than or equal to 1."],
            "preferences.bed": ['"waterbed" is not a valid choice.'],
            "companions.0.name": ["This field is required."],
        }

    def test_non_field_errors_become_the_message(self, client):
        response = client.post(
            "/api/test/validate/",
            {"guests": 9, "preferences": {}, "companions": []},
            format="json",
        )
        assert error_of(response) == {
            "code": "validation_error",
            "message": "No room sleeps that many guests.",
        }

    def test_a_bare_validation_error_is_the_message(self, client):
        response = client.get("/api/test/bare-validation/")
        assert response.status_code == 400
        assert error_of(response) == {
            "code": "validation_error",
            "message": "Check-in can't be in the past.",
        }

    def test_unreadable_json_is_a_parse_error(self, client):
        response = client.post("/api/test/validate/", "{not json", content_type="application/json")
        assert response.status_code == 400
        assert error_of(response) == {
            "code": "parse_error",
            "message": "We couldn't read that request. Please try again.",
        }


class TestCodes:
    def test_a_rule_keeps_its_own_code_status_and_message(self, client):
        response = client.get("/api/test/room-taken/")
        assert response.status_code == 409
        assert error_of(response) == {
            "code": "room_unavailable",
            "message": "That room was just booked.",
        }

    def test_a_message_written_for_the_error_is_kept(self, client):
        response = client.get("/api/test/custom-permission/")
        assert response.status_code == 403
        assert error_of(response) == {
            "code": "permission_denied",
            "message": "Only the guest who booked can see this.",
        }

    def test_django_404_is_not_found_without_its_internal_message(self, client):
        response = client.get("/api/test/django-404/")
        assert response.status_code == 404
        assert error_of(response) == {"code": "not_found", "message": "We couldn't find that."}

    def test_django_permission_denied_is_permission_denied(self, client):
        response = client.get("/api/test/django-permission/")
        assert response.status_code == 403
        assert error_of(response)["code"] == "permission_denied"

    def test_wrong_method_keeps_the_allow_header(self, client):
        response = client.delete("/api/test/room-taken/")
        assert response.status_code == 405
        assert error_of(response)["code"] == "method_not_allowed"
        assert "GET" in response["Allow"]

    def test_throttling_keeps_retry_after(self, client, settings):
        settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
        cache.clear()
        assert client.get("/api/test/throttled/").status_code == 200
        response = client.get("/api/test/throttled/")
        assert response.status_code == 429
        assert error_of(response) == {
            "code": "throttled",
            "message": "Too many requests. Please wait a moment and try again.",
        }
        assert int(response["Retry-After"]) > 0


@pytest.mark.django_db
class TestSignIn:
    def test_signed_out_is_401_not_403(self, client):
        response = client.get("/api/test/signed-in-only/")
        assert response.status_code == 401
        assert error_of(response) == {
            "code": "not_authenticated",
            "message": "Please sign in to continue.",
        }

    def test_missing_csrf_token_on_a_drf_view_is_csrf_failed(self, guest):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(guest)
        response = client.post("/api/test/validate/", {}, format="json")
        assert response.status_code == 403
        assert error_of(response) == {
            "code": "csrf_failed",
            "message": "Your page is out of date. Refresh it and try again.",
        }


class TestDjangoHandlers:
    def test_unknown_api_url_is_json(self, client):
        response = client.get("/api/test/nothing-here/")
        assert response.status_code == 404
        assert error_of(response) == {"code": "not_found", "message": "We couldn't find that."}

    def test_a_crash_is_json_and_reveals_nothing(self):
        client = APIClient(raise_request_exception=False)
        response = client.get("/api/test/crash/")
        assert response.status_code == 500
        assert error_of(response) == {
            "code": "server_error",
            "message": "Something went wrong on our side. Please try again.",
        }
        assert b"postgres" not in response.content
        assert b"RuntimeError" not in response.content

    def test_pages_outside_the_api_keep_django_pages(self):
        client = APIClient(raise_request_exception=False)
        response = client.get("/not-api/crash/")
        assert response.status_code == 500
        assert response["Content-Type"].startswith("text/html")

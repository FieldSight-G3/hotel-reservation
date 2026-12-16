"""Sign-up, sign-in and profile endpoints, end to end through the URL conf."""

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.roles import Role, get_role
from conftest import PASSWORD

AUTH = "/api/auth/browser/v1"
ME = "/api/users/me/"


def csrf_client() -> APIClient:
    """A client that enforces CSRF like a browser, primed with the csrftoken cookie."""
    client = APIClient(enforce_csrf_checks=True)
    client.get(f"{AUTH}/config")
    client.defaults["HTTP_X_CSRFTOKEN"] = client.cookies["csrftoken"].value
    return client


@pytest.mark.django_db
class TestSignUpAndSignIn:
    def test_signup_creates_guest_and_signs_in(self):
        client = csrf_client()
        response = client.post(
            f"{AUTH}/auth/signup",
            {"email": "New.Guest@Example.com", "password": PASSWORD},
            format="json",
        )
        assert response.status_code == 200, response.json()
        user = User.objects.get()
        assert user.email == "new.guest@example.com"
        assert get_role(user) is Role.GUEST
        assert client.get(ME).json()["role"] == "Guest"

    def test_signup_rejects_duplicate_email_in_other_case(self, guest):
        response = csrf_client().post(
            f"{AUTH}/auth/signup",
            {"email": "GUEST@example.com", "password": PASSWORD},
            format="json",
        )
        assert response.status_code == 400
        assert any(e.get("param") == "email" for e in response.json()["errors"])

    def test_signup_rejects_weak_password(self):
        response = csrf_client().post(
            f"{AUTH}/auth/signup", {"email": "a@example.com", "password": "123"}, format="json"
        )
        assert response.status_code == 400
        assert not User.objects.exists()

    def test_login_with_any_capitalization(self, guest):
        client = csrf_client()
        response = client.post(
            f"{AUTH}/auth/login",
            {"email": "Guest@EXAMPLE.com", "password": PASSWORD},
            format="json",
        )
        assert response.status_code == 200
        assert response.json()["data"]["user"]["email"] == "guest@example.com"

    def test_login_wrong_password(self, guest):
        response = csrf_client().post(
            f"{AUTH}/auth/login", {"email": guest.email, "password": "nope-nope"}, format="json"
        )
        assert response.status_code == 400

    def test_login_requires_csrf(self, guest):
        client = APIClient(enforce_csrf_checks=True)
        response = client.post(
            f"{AUTH}/auth/login", {"email": guest.email, "password": PASSWORD}, format="json"
        )
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "csrf_failed"

    def test_session_is_401_when_signed_out(self):
        assert APIClient().get(f"{AUTH}/auth/session").status_code == 401

    def test_logout(self, guest):
        client = csrf_client()
        client.post(
            f"{AUTH}/auth/login", {"email": guest.email, "password": PASSWORD}, format="json"
        )
        assert client.get(ME).status_code == 200
        client.defaults["HTTP_X_CSRFTOKEN"] = client.cookies["csrftoken"].value
        client.delete(f"{AUTH}/auth/session")
        assert client.get(ME).status_code == 401


@pytest.mark.django_db
class TestGitHubProviderToggle:
    def providers(self):
        data = APIClient().get(f"{AUTH}/config").json()["data"]
        return [p["id"] for p in data["socialaccount"]["providers"]]

    @override_settings(SOCIALACCOUNT_PROVIDERS={"github": {"SCOPE": ["user:email"]}})
    def test_github_hidden_without_credentials(self):
        assert "github" not in self.providers()

    @override_settings(
        SOCIALACCOUNT_PROVIDERS={
            "github": {
                "SCOPE": ["user:email"],
                "APPS": [{"client_id": "id", "secret": "secret"}],
            }
        }
    )
    def test_github_offered_with_credentials(self):
        assert self.providers() == ["github"]


@pytest.mark.django_db
class TestMe:
    def test_requires_sign_in(self, api_client):
        response = api_client.get(ME)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "not_authenticated"

    def test_read_profile(self, api_client, manager):
        api_client.force_authenticate(manager)
        data = api_client.get(ME).json()
        assert data["email"] == "manager@example.com"
        assert data["role"] == "Manager"
        assert data["preferences"]["bed_type"] == "no_preference"
        assert "stripe_customer_id" not in data
        assert "password" not in data

    def test_update_personal_info(self, api_client, guest):
        api_client.force_authenticate(guest)
        response = api_client.patch(
            ME,
            {"first_name": "Ana", "last_name": "Lima", "phone": "+1 555 123 4567"},
            format="json",
        )
        assert response.status_code == 200, response.json()
        guest.refresh_from_db()
        assert (guest.first_name, guest.phone) == ("Ana", "+1 555 123 4567")

    def test_patch_one_preference_keeps_the_others(self, api_client, guest):
        guest.preferences = {"bed_type": "king", "smoking": False}
        guest.save()
        api_client.force_authenticate(guest)
        response = api_client.patch(ME, {"preferences": {"floor": "high"}}, format="json")
        assert response.status_code == 200, response.json()
        guest.refresh_from_db()
        assert guest.preferences == {"bed_type": "king", "smoking": False, "floor": "high"}

    @pytest.mark.parametrize(
        "payload",
        [
            {"phone": "call me"},
            {"preferences": {"bed_type": "waterbed"}},
            {"preferences": {"notes": "x" * 501}},
            {"preferences": "king"},
        ],
    )
    def test_rejects_invalid_data(self, api_client, guest, payload):
        api_client.force_authenticate(guest)
        response = api_client.patch(ME, payload, format="json")
        assert response.status_code == 400
        assert response.json()["error"]["code"] == "validation_error"

    def test_preference_errors_name_the_nested_field(self, api_client, guest):
        api_client.force_authenticate(guest)
        response = api_client.patch(ME, {"preferences": {"bed_type": "waterbed"}}, format="json")
        assert list(response.json()["error"]["fields"]) == ["preferences.bed_type"]

    def test_cannot_change_email_role_or_stripe_id(self, api_client, guest):
        api_client.force_authenticate(guest)
        api_client.patch(
            ME,
            {"email": "x@example.com", "role": "Admin", "stripe_customer_id": "cus_x"},
            format="json",
        )
        guest.refresh_from_db()
        assert guest.email == "guest@example.com"
        assert get_role(User.objects.get(pk=guest.pk)) is Role.GUEST
        assert guest.stripe_customer_id == ""

    def test_delete_deactivates_and_signs_out(self, guest):
        client = APIClient()
        client.login(username=guest.email, password=PASSWORD)
        assert client.delete(ME).status_code == 204
        guest.refresh_from_db()
        assert guest.is_active is False
        assert User.objects.filter(pk=guest.pk).exists()
        assert client.get(ME).status_code == 401


@pytest.mark.django_db
class TestDjangoAdmin:
    def test_add_user_page_works(self):
        root = User.objects.create_superuser("root@example.com", PASSWORD)
        client = APIClient()
        client.force_login(root)
        assert client.get("/admin/accounts/user/add/").status_code == 200
        response = client.post(
            "/admin/accounts/user/add/",
            {
                "email": "Staff@Example.com",
                "usable_password": "true",
                "password1": PASSWORD,
                "password2": PASSWORD,
            },
        )
        assert response.status_code == 302, response.content[:2000]
        created = User.objects.get(email="staff@example.com")
        assert get_role(created) is Role.GUEST
        assert client.get(f"/admin/accounts/user/{created.pk}/change/").status_code == 200


@pytest.mark.django_db
def test_openapi_schema_includes_profile(api_client):
    response = api_client.get("/api/schema/")
    assert response.status_code == 200
    assert b"/api/users/me/" in response.content


@pytest.mark.django_db
def test_allauth_spec_is_served(api_client):
    assert api_client.get("/api/auth/openapi.json").status_code == 200

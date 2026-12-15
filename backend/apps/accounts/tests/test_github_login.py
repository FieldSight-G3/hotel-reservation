"""GitHub sign-in end to end, against a fake GitHub (no network, no secrets)."""

import pytest
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.models import SocialAccount, SocialToken

from apps.accounts.models import User
from apps.accounts.roles import Role, get_role
from conftest import PASSWORD

from .github_fake import (
    AUTH,
    GITHUB_SETTINGS,
    FakeGitHub,
    browser,
    query_of,
    return_from_github,
    start_github_login,
)

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("github_enabled")]


@pytest.fixture
def github_enabled(settings):
    settings.SOCIALACCOUNT_PROVIDERS = GITHUB_SETTINGS


@pytest.fixture
def github(monkeypatch):
    fake = FakeGitHub()
    monkeypatch.setattr(DefaultSocialAccountAdapter, "get_requests_session", lambda self: fake)
    return fake


def sign_in_with_github(client=None, next_path="/profile"):
    client = client or browser()
    state = start_github_login(client, next_path)["state"]
    return client, return_from_github(client, state)


def test_redirect_uses_the_sites_own_address():
    """Guards the Vite-proxy bug: GitHub must send people back to :5173, not :8000."""
    params = start_github_login(browser(host="localhost:5173"))
    assert params["redirect_uri"] == "http://localhost:5173/api/accounts/github/login/callback/"
    assert params["client_id"] == "test-client-id"
    assert params["scope"] == "user:email"


def test_redirect_uses_forwarded_host_behind_cloudfront(settings):
    """What DJANGO_BEHIND_PROXY=True turns on in production."""
    settings.USE_X_FORWARDED_HOST = True
    settings.ALLOWED_HOSTS = ["willow.example", "internal-alb"]
    client = browser(host="internal-alb")
    client.defaults["HTTP_X_FORWARDED_HOST"] = "willow.example"
    params = start_github_login(client)
    assert params["redirect_uri"].startswith("http://willow.example/api/accounts/github/")


def test_new_user_signs_in_as_guest(github):
    client, landing = sign_in_with_github()
    assert landing == "/auth/callback?next=/profile"

    session = client.get(f"{AUTH}/auth/session").json()
    assert session["meta"]["is_authenticated"] is True

    user = User.objects.get()
    assert user.email == "octo@example.com"
    assert get_role(user) is Role.GUEST
    assert not user.has_usable_password()
    account = SocialAccount.objects.get(user=user)
    assert (account.provider, account.uid) == ("github", "4242")
    assert not SocialToken.objects.exists(), "GitHub access tokens must not be stored"


def test_returning_user_gets_the_same_account(github):
    sign_in_with_github()
    sign_in_with_github()
    assert User.objects.count() == 1
    assert SocialAccount.objects.count() == 1


def test_reused_sign_in_link_is_refused(github):
    client = browser()
    state = start_github_login(client)["state"]
    return_from_github(client, state)
    replay = return_from_github(client, state)
    assert query_of(replay)["error"] == "unknown"


def test_cancelling_on_github(github):
    client = browser()
    state = start_github_login(client)["state"]
    response = client.get(
        "/api/accounts/github/login/callback/", {"error": "access_denied", "state": state}
    )
    assert query_of(response["Location"])["error"] == "cancelled"
    assert not User.objects.exists()


def test_closed_account_is_refused_with_explicit_code(github):
    sign_in_with_github()
    User.objects.update(is_active=False)

    client, landing = sign_in_with_github(next_path="/profile")
    params = query_of(landing)
    assert params["error"] == "account_closed"
    assert params["next"] == "/profile"
    assert client.get(f"{AUTH}/auth/session").status_code == 401


def test_hidden_github_email_asks_for_one(monkeypatch):
    fake = FakeGitHub(email=None)
    monkeypatch.setattr(DefaultSocialAccountAdapter, "get_requests_session", lambda self: fake)
    client, _ = sign_in_with_github()

    session = client.get(f"{AUTH}/auth/session").json()
    assert session["meta"]["is_authenticated"] is False
    pending = [f for f in session["data"]["flows"] if f.get("is_pending")]
    assert [f["id"] for f in pending] == ["provider_signup"]

    response = client.post(
        f"{AUTH}/auth/provider/signup",
        {"email": "Private.Octo@Example.com"},
        format="json",
        HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
    )
    assert response.status_code == 200, response.json()
    user = User.objects.get()
    assert user.email == "private.octo@example.com"
    assert get_role(user) is Role.GUEST


def test_github_email_matching_a_password_account_is_not_auto_linked(github):
    """Knowing someone's email must not be enough to take over their account."""
    owner = User.objects.create_user("octo@example.com", PASSWORD)
    client, _ = sign_in_with_github()
    assert not SocialAccount.objects.filter(user=owner).exists()
    session = client.get(f"{AUTH}/auth/session").json()
    assert session["meta"]["is_authenticated"] is False


def test_password_login_to_closed_account_says_closed(make_user):
    make_user("closed@example.com", is_active=False)
    client = browser()
    response = client.post(
        f"{AUTH}/auth/login",
        {"email": "closed@example.com", "password": PASSWORD},
        format="json",
        HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
    )
    assert response.status_code == 400
    assert [e["code"] for e in response.json()["errors"]] == ["account_closed"]


def test_wrong_password_to_closed_account_does_not_reveal_it(make_user):
    make_user("closed@example.com", is_active=False)
    client = browser()
    response = client.post(
        f"{AUTH}/auth/login",
        {"email": "closed@example.com", "password": "not-the-password"},
        format="json",
        HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
    )
    assert response.status_code == 400
    assert "account_closed" not in [e.get("code") for e in response.json()["errors"]]

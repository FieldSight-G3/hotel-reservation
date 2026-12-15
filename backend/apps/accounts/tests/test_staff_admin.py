"""Staff auto-promotion: verified @skillstorm.com GitHub sign-ins start as Admin."""

import logging

import pytest
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from apps.accounts.models import User
from apps.accounts.roles import Role, email_in_domains, get_role, set_role
from conftest import PASSWORD

from .github_fake import (
    AUTH,
    GITHUB_SETTINGS,
    FakeGitHub,
    browser,
    return_from_github,
    start_github_login,
)


@pytest.mark.parametrize(
    ("email", "expected"),
    [
        ("kai@skillstorm.com", True),
        ("Kai@SkillStorm.COM", True),
        ("kai@mail.skillstorm.com", False),
        ("kai@skillstorm.com.evil.io", False),
        ("kai@notskillstorm.com", False),
        ("skillstorm.com@evil.io", False),
        ("", False),
        (None, False),
        ("no-at-sign", False),
    ],
)
def test_email_in_domains(email, expected):
    assert email_in_domains(email, ["skillstorm.com"]) is expected


def test_email_in_domains_accepts_leading_at_and_ignores_blanks():
    assert email_in_domains("a@skillstorm.com", ["@SkillStorm.com", "", "  "])
    assert not email_in_domains("a@skillstorm.com", [])


@pytest.fixture
def staff_domain(settings):
    settings.SOCIALACCOUNT_PROVIDERS = GITHUB_SETTINGS
    settings.ADMIN_EMAIL_DOMAINS = ["skillstorm.com"]


def use_github(monkeypatch, **kwargs):
    fake = FakeGitHub(**kwargs)
    monkeypatch.setattr(DefaultSocialAccountAdapter, "get_requests_session", lambda self: fake)
    return fake


def github_sign_in():
    client = browser()
    return_from_github(client, start_github_login(client)["state"])
    return client


@pytest.mark.django_db
@pytest.mark.usefixtures("staff_domain")
class TestStaffAutoAdmin:
    def test_verified_staff_email_becomes_admin_not_superuser(self, monkeypatch, caplog):
        use_github(monkeypatch, email="Kai@SkillStorm.com")
        with caplog.at_level(logging.WARNING, logger="apps.accounts.adapters"):
            github_sign_in()
        user = User.objects.get()
        assert get_role(user) is Role.ADMIN
        assert not user.is_superuser
        assert not user.is_staff
        assert "Granted Admin to kai@skillstorm.com" in caplog.text

    def test_unverified_staff_email_stays_guest(self, monkeypatch):
        use_github(monkeypatch, email="kai@skillstorm.com", verified=False)
        github_sign_in()
        user = User.objects.get()
        assert user.email == "kai@skillstorm.com"  # the domain matches...
        assert get_role(user) is Role.GUEST  # ...but GitHub didn't vouch for it

    def test_other_domains_stay_guest(self, monkeypatch):
        use_github(monkeypatch, email="kai@skillstorm.com.evil.io")
        github_sign_in()
        assert get_role(User.objects.get()) is Role.GUEST

    def test_typed_staff_email_after_hidden_github_email_stays_guest(self, monkeypatch):
        """GitHub shared no email, so the one typed in is unverified."""
        use_github(monkeypatch, email=None)
        client = github_sign_in()
        response = client.post(
            f"{AUTH}/auth/provider/signup",
            {"email": "kai@skillstorm.com"},
            format="json",
            HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
        )
        assert response.status_code == 200, response.json()
        assert get_role(User.objects.get()) is Role.GUEST

    def test_password_signup_with_staff_email_stays_guest(self):
        client = browser()
        response = client.post(
            f"{AUTH}/auth/signup",
            {"email": "kai@skillstorm.com", "password": PASSWORD},
            format="json",
            HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
        )
        assert response.status_code == 200, response.json()
        assert get_role(User.objects.get()) is Role.GUEST

    def test_demoted_admin_is_not_promoted_again(self, monkeypatch):
        use_github(monkeypatch, email="kai@skillstorm.com")
        github_sign_in()
        user = User.objects.get()
        set_role(user, Role.GUEST)

        github_sign_in()
        assert User.objects.count() == 1
        assert get_role(User.objects.get(pk=user.pk)) is Role.GUEST


@pytest.mark.django_db
def test_off_when_no_domains_configured(settings, monkeypatch):
    settings.SOCIALACCOUNT_PROVIDERS = GITHUB_SETTINGS
    settings.ADMIN_EMAIL_DOMAINS = []
    use_github(monkeypatch, email="kai@skillstorm.com")
    github_sign_in()
    assert get_role(User.objects.get()) is Role.GUEST

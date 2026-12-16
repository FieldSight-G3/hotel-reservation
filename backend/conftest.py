"""Shared pytest fixtures: users in each role and API clients."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.roles import Role, set_role
from apps.payments.fake_gateway import FakeGateway
from apps.payments.gateway import get_gateway

PASSWORD = "Sunny-Beach-2026!"


@pytest.fixture(autouse=True)
def payment_gateway(settings):
    """Replace Stripe with an in-memory fake in every test, so none can contact Stripe."""
    settings.PAYMENT_GATEWAY = f"{FakeGateway.__module__}.{FakeGateway.__name__}"
    get_gateway.cache_clear()
    yield get_gateway()
    get_gateway.cache_clear()


@pytest.fixture
def api_client() -> APIClient:
    """Return an anonymous DRF test client."""
    return APIClient()


@pytest.fixture
def make_user(db):
    """Return a factory that creates a user with the given role."""

    def _make(email: str = "guest@example.com", role: Role | None = Role.GUEST, **extra):
        user = User.objects.create_user(email=email, password=PASSWORD, **extra)
        if role is not None:
            set_role(user, role)
        return user

    return _make


@pytest.fixture
def guest(make_user):
    """Return a user in the Guest role."""
    return make_user("guest@example.com", Role.GUEST)


@pytest.fixture
def manager(make_user):
    """Return a user in the Manager role."""
    return make_user("manager@example.com", Role.MANAGER)


@pytest.fixture
def admin_user(make_user):
    """Return a user in the Admin role."""
    return make_user("admin@example.com", Role.ADMIN)

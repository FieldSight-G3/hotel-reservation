"""Permission classes, tested against small throwaway views."""

from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from apps.accounts.permissions import (
    IsAdmin,
    IsGuest,
    IsManager,
    IsManagerOrReadOnly,
    IsOwnerOrAdmin,
)

factory = APIRequestFactory()


def make_view(permission):
    class View(APIView):
        permission_classes = [permission]

        def get(self, request):
            return Response({"ok": True})

        def post(self, request):
            return Response({"ok": True})

    return View.as_view()


def call(view, method, user):
    request = getattr(factory, method)("/x/")
    if user is not None:
        force_authenticate(request, user=user)
    return view(request).status_code


@pytest.fixture
def users(guest, manager, admin_user):
    return {"anon": None, "guest": guest, "manager": manager, "admin": admin_user}


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("permission", "allowed"),
    [
        (IsGuest, {"guest", "manager", "admin"}),
        (IsManager, {"manager", "admin"}),
        (IsAdmin, {"admin"}),
    ],
)
def test_role_permissions(users, permission, allowed):
    view = make_view(permission)
    for name, user in users.items():
        expected = 200 if name in allowed else 403
        assert call(view, "get", user) == expected, name


@pytest.mark.django_db
def test_anonymous_is_rejected_by_role_classes(db):
    for permission in (IsGuest, IsManager, IsAdmin):
        assert call(make_view(permission), "get", None) in (401, 403)


@pytest.mark.django_db
def test_manager_or_read_only(users):
    view = make_view(IsManagerOrReadOnly)
    for user in users.values():
        assert call(view, "get", user) == 200
    assert call(view, "post", None) == 403
    assert call(view, "post", users["guest"]) == 403
    assert call(view, "post", users["manager"]) == 200
    assert call(view, "post", users["admin"]) == 200


def make_object_view(permission, obj, owner_field=None):
    class View(APIView):
        permission_classes = [permission]

        def get(self, request):
            self.check_object_permissions(request, obj)
            return Response({"ok": True})

    if owner_field:
        View.owner_field = owner_field
    return View.as_view()


@pytest.mark.django_db
class TestIsOwnerOrAdmin:
    def test_default_owner_field_is_user(self, guest, make_user):
        other = make_user("other@example.com")
        record = SimpleNamespace(user=guest)
        view = make_object_view(IsOwnerOrAdmin, record)
        assert call(view, "get", guest) == 200
        assert call(view, "get", other) == 403

    def test_owner_field_set_on_view(self, guest, make_user):
        other = make_user("other@example.com")
        record = SimpleNamespace(guest=guest)
        view = make_object_view(IsOwnerOrAdmin, record, owner_field="guest")
        assert call(view, "get", guest) == 200
        assert call(view, "get", other) == 403

    def test_owner_field_bound_with_using(self, guest, make_user):
        other = make_user("other@example.com")
        record = SimpleNamespace(guest=guest)
        view = make_object_view(IsOwnerOrAdmin.using("guest"), record)
        assert call(view, "get", guest) == 200
        assert call(view, "get", other) == 403

    def test_nested_owner_field(self, guest, make_user):
        other = make_user("other@example.com")
        payment = SimpleNamespace(reservation=SimpleNamespace(guest=guest))
        for path in ("reservation.guest", "reservation__guest"):
            view = make_object_view(IsOwnerOrAdmin.using(path), payment)
            assert call(view, "get", guest) == 200
            assert call(view, "get", other) == 403

    def test_owner_id_field(self, guest, make_user):
        other = make_user("other@example.com")
        record = SimpleNamespace(guest_id=guest.pk)
        view = make_object_view(IsOwnerOrAdmin.using("guest_id"), record)
        assert call(view, "get", guest) == 200
        assert call(view, "get", other) == 403

    def test_admin_can_access_any_object(self, guest, admin_user):
        view = make_object_view(IsOwnerOrAdmin, SimpleNamespace(user=guest))
        assert call(view, "get", admin_user) == 200

    def test_manager_is_not_an_owner(self, guest, manager):
        view = make_object_view(IsOwnerOrAdmin, SimpleNamespace(user=guest))
        assert call(view, "get", manager) == 403

    def test_missing_owner_denies(self, guest):
        view = make_object_view(IsOwnerOrAdmin, SimpleNamespace(user=None))
        assert call(view, "get", guest) == 403

    def test_anonymous_denied(self, guest):
        view = make_object_view(IsOwnerOrAdmin, SimpleNamespace(user=guest))
        request = factory.get("/x/")
        request.user = AnonymousUser()
        assert view(request).status_code == 403

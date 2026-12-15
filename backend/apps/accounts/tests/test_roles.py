import importlib

import pytest
from django.apps import apps as django_apps
from django.contrib.auth.models import AnonymousUser, Group
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.models import User
from apps.accounts.roles import Role, get_role, has_role, set_role
from conftest import PASSWORD


@pytest.mark.django_db
class TestRoles:
    def test_data_migration_creates_and_removes_role_groups(self):
        """Calls the migration's functions directly, so it doesn't depend on
        rows surviving from an earlier run (pytest --reuse-db)."""
        migration = importlib.import_module("apps.accounts.migrations.0002_create_role_groups")
        Group.objects.all().delete()

        migration.create_groups(django_apps, None)
        migration.create_groups(django_apps, None)  # safe to run twice
        assert sorted(Group.objects.values_list("name", flat=True)) == [
            "Admin",
            "Guest",
            "Manager",
        ]

        migration.delete_groups(django_apps, None)
        assert not Group.objects.exists()

    def test_new_user_starts_as_guest(self):
        user = User.objects.create_user("new@example.com", PASSWORD)
        assert get_role(user) is Role.GUEST
        assert list(user.groups.values_list("name", flat=True)) == ["Guest"]

    def test_set_role_replaces_previous_role(self, guest):
        set_role(guest, Role.MANAGER)
        assert get_role(guest) is Role.MANAGER
        assert list(guest.groups.values_list("name", flat=True)) == ["Manager"]
        set_role(guest, "Admin")
        assert list(guest.groups.values_list("name", flat=True)) == ["Admin"]

    def test_set_role_keeps_unrelated_groups(self, guest):
        other = Group.objects.create(name="Newsletter")
        guest.groups.add(other)
        set_role(guest, Role.MANAGER)
        assert set(guest.groups.values_list("name", flat=True)) == {"Manager", "Newsletter"}

    def test_set_role_rejects_unknown_role(self, guest):
        with pytest.raises(ValueError):
            set_role(guest, "Owner")

    @pytest.mark.parametrize(
        ("role", "expected"),
        [
            (Role.GUEST, {"Guest": True, "Manager": False, "Admin": False}),
            (Role.MANAGER, {"Guest": True, "Manager": True, "Admin": False}),
            (Role.ADMIN, {"Guest": True, "Manager": True, "Admin": True}),
        ],
    )
    def test_each_role_includes_the_ones_below(self, make_user, role, expected):
        user = make_user(role=role)
        assert {name: has_role(user, name) for name in expected} == expected

    def test_superuser_counts_as_admin(self):
        root = User.objects.create_superuser("root@example.com", PASSWORD)
        set_role(root, Role.GUEST)
        assert get_role(root) is Role.ADMIN
        assert has_role(root, Role.ADMIN)

    def test_anonymous_and_roleless_users_have_no_role(self, make_user):
        assert get_role(AnonymousUser()) is None
        assert not has_role(AnonymousUser(), Role.GUEST)
        user = make_user(role=None)
        user.groups.clear()
        fresh = User.objects.get(pk=user.pk)
        assert get_role(fresh) is None
        assert not has_role(fresh, Role.GUEST)


@pytest.mark.django_db
def test_new_user_is_guest_even_if_role_groups_are_missing():
    """transaction=True tests (like a concurrent-booking test) flush every table,
    including the groups the data migration created. Roles must still work.
    """
    Group.objects.all().delete()
    user = User.objects.create_user("flushed@example.com", PASSWORD)
    assert get_role(user) is Role.GUEST


@pytest.mark.django_db
class TestSetRoleCommand:
    def test_sets_role_case_insensitively(self, guest, capsys):
        call_command("set_role", "GUEST@Example.com", "Manager")
        assert get_role(User.objects.get(pk=guest.pk)) is Role.MANAGER
        assert "guest@example.com is now Manager." in capsys.readouterr().out

    def test_unknown_email(self, db):
        with pytest.raises(CommandError, match="No user"):
            call_command("set_role", "nobody@example.com", "Admin")

    def test_unknown_role(self, guest):
        with pytest.raises(CommandError):
            call_command("set_role", guest.email, "Owner")

    def test_warns_for_superuser(self, capsys):
        User.objects.create_superuser("root@example.com", PASSWORD)
        call_command("set_role", "root@example.com", "Guest")
        assert "still count as Admin" in capsys.readouterr().err

"""Roles: Guest, Manager and Admin, modeled as Django groups.

Each user is in exactly one role group. Roles are ranked, and a higher role
includes everything a lower one can do, so a Manager passes every Guest check
and an Admin passes every Manager check. A superuser counts as an Admin
whatever groups they are in.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from typing import Any

from django.contrib.auth.models import Group
from django.db import transaction


class Role(StrEnum):
    """The three roles. Values are the Django group names."""

    GUEST = "Guest"
    MANAGER = "Manager"
    ADMIN = "Admin"


#: Roles from least to most access.
ROLE_ORDER: tuple[Role, ...] = (Role.GUEST, Role.MANAGER, Role.ADMIN)
ROLE_NAMES: tuple[str, ...] = tuple(role.value for role in ROLE_ORDER)

_CACHE_ATTR = "_cached_role"


def get_role(user: Any) -> Role | None:
    """Return the user's role, or ``None`` for anonymous users and users with no role.

    The answer is cached on the user object for the rest of the request.

    Args:
        user: A user or ``AnonymousUser``.

    Returns:
        The highest role the user holds.

    """
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    if user.is_superuser:
        return Role.ADMIN
    if not hasattr(user, _CACHE_ATTR):
        names = set(user.groups.filter(name__in=ROLE_NAMES).values_list("name", flat=True))
        held = [role for role in ROLE_ORDER if role.value in names]
        setattr(user, _CACHE_ATTR, held[-1] if held else None)
    return getattr(user, _CACHE_ATTR)


def has_role(user: Any, required: Role | str) -> bool:
    """Tell whether the user's role is ``required`` or a higher one.

    Args:
        user: A user or ``AnonymousUser``.
        required: The minimum role.

    Returns:
        ``True`` if the user's role ranks at or above ``required``.

    Raises:
        ValueError: If ``required`` is not a role name.

    """
    required = Role(required)
    role = get_role(user)
    return role is not None and ROLE_ORDER.index(role) >= ROLE_ORDER.index(required)


def email_in_domains(email: str | None, domains: Iterable[str]) -> bool:
    """Tell whether ``email`` belongs to exactly one of ``domains``.

    Matching is exact and case-insensitive: ``a@skillstorm.com`` matches
    ``skillstorm.com``, but sub-domains and look-alikes such as
    ``a@mail.skillstorm.com`` or ``a@skillstorm.com.evil.io`` do not.

    Args:
        email: The address to check.
        domains: Domain names, with or without a leading ``@``.

    Returns:
        ``True`` if the part after the last ``@`` is one of ``domains``.

    """
    if not email or "@" not in email:
        return False
    domain = email.rsplit("@", 1)[1].strip().lower()
    wanted = {d.strip().lower().lstrip("@") for d in domains if d and d.strip()}
    return domain in wanted


def set_role(user: Any, role: Role | str) -> None:
    """Put the user in exactly one role group, replacing any other role.

    Creates the group if it is missing, so it also works in tests that flush
    the tables the data migration filled.

    Args:
        user: A saved user.
        role: The new role.

    Raises:
        ValueError: If ``role`` is not a role name.

    """
    role = Role(role)
    with transaction.atomic():
        group, _ = Group.objects.get_or_create(name=role.value)
        others = Group.objects.filter(name__in=ROLE_NAMES).exclude(pk=group.pk)
        user.groups.remove(*others)
        user.groups.add(group)
    if hasattr(user, _CACHE_ATTR):
        delattr(user, _CACHE_ATTR)

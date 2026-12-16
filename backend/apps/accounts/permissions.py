"""DRF permission classes for the three roles.

Use these on every endpoint; hiding a button in the UI is not access control.

Example::

    class RoomViewSet(viewsets.ModelViewSet):
        permission_classes = [IsManagerOrReadOnly]

    class ReservationViewSet(viewsets.ModelViewSet):
        permission_classes = [IsOwnerOrAdmin]
        owner_field = "guest"

        def get_queryset(self):
            # IsOwnerOrAdmin checks single objects only. Filter lists yourself.
            qs = Reservation.objects.all()
            if not has_role(self.request.user, Role.ADMIN):
                qs = qs.filter(guest=self.request.user)
            return qs
"""

from __future__ import annotations

from typing import Any

from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from .roles import Role, has_role


class HasRole(BasePermission):
    """Allow signed-in users whose role is ``required_role`` or higher.

    Subclass and set ``required_role``; the three role classes below do that.
    """

    required_role: Role = Role.GUEST
    message = "You do not have permission to do this."

    def has_permission(self, request: Request, view: APIView) -> bool:
        """Check the user's role against ``required_role``."""
        return has_role(request.user, self.required_role)


class IsGuest(HasRole):
    """Allow any signed-in user with a role (every role includes Guest)."""

    required_role = Role.GUEST


class IsManager(HasRole):
    """Allow Managers and Admins."""

    required_role = Role.MANAGER


class IsAdmin(HasRole):
    """Allow Admins (including superusers)."""

    required_role = Role.ADMIN


class IsManagerOrReadOnly(BasePermission):
    """Let anyone read; only Managers and Admins may write.

    Reading includes anonymous visitors, so guests can browse rooms before
    signing in.
    """

    message = "Only hotel managers can change this."

    def has_permission(self, request: Request, view: APIView) -> bool:
        """Allow safe methods for everyone and writes for Managers."""
        if request.method in SAFE_METHODS:
            return True
        return has_role(request.user, Role.MANAGER)


class IsOwnerOrAdmin(BasePermission):
    """Allow the object's owner, or any Admin.

    The owner is found by following ``owner_field`` from the object. Set it
    on the view (``owner_field = "guest"``), or bind it to the class with
    :meth:`using`. Dotted or ``__`` paths are followed, for example
    ``"reservation.guest"``. Defaults to ``"user"``.

    This checks **single objects only** (retrieve, update, destroy). DRF does
    not call it for list endpoints, so filter ``get_queryset()`` by owner.
    """

    owner_field = "user"
    message = "You can only access your own records."

    @classmethod
    def using(cls, owner_field: str) -> type[IsOwnerOrAdmin]:
        """Return a subclass bound to ``owner_field``.

        Example: ``permission_classes = [IsOwnerOrAdmin.using("guest")]``.
        """
        return type(f"IsOwnerOrAdmin_{owner_field}", (cls,), {"owner_field": owner_field})

    def has_permission(self, request: Request, view: APIView) -> bool:
        """Require a signed-in user with a role."""
        return has_role(request.user, Role.GUEST)

    def has_object_permission(self, request: Request, view: APIView, obj: Any) -> bool:
        """Allow Admins, or the user the owner field points at."""
        if has_role(request.user, Role.ADMIN):
            return True
        field = getattr(view, "owner_field", None) or self.owner_field
        owner: Any = obj
        for part in field.replace("__", ".").split("."):
            owner = getattr(owner, part, None)
            if owner is None:
                return False
        owner_pk = getattr(owner, "pk", owner)
        return owner_pk == request.user.pk

"""Views for the signed-in user's own profile.

Sign-up, sign-in, sign-out and password changes are served by allauth's
headless API under ``/api/auth/``; this module only covers profile data.
"""

from __future__ import annotations

from django.contrib.auth import logout
from django.db.models.query import QuerySet
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from .models import User
from .serializers import UserSerializer


class MeView(generics.RetrieveUpdateDestroyAPIView):
    """Read, update or close the signed-in user's own account.

    ``DELETE`` deactivates the account and signs the user out instead of
    deleting the row, so reservations and payments keep their guest.
    """

    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "put", "patch", "delete", "head", "options"]

    def get_queryset(self) -> QuerySet[User]:
        """Limit the queryset to the signed-in user."""
        return User.objects.filter(pk=self.request.user.pk)

    def get_object(self) -> User:
        """Return the signed-in user."""
        return self.request.user

    def destroy(self, request: Request, *args: object, **kwargs: object) -> Response:
        """Deactivate the account and end the session."""
        user = self.get_object()
        user.is_active = False
        user.save(update_fields=["is_active"])
        logout(request)
        return Response(status=204)

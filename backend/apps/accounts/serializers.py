"""Serializers for the signed-in user's profile."""

from __future__ import annotations

from typing import Any

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import User
from .roles import get_role


class PreferencesSerializer(serializers.Serializer):
    """Stay preferences, stored in ``User.preferences``.

    Only these keys are stored (unknown keys are dropped), so the JSON column
    cannot fill up with arbitrary data. Missing keys read back as their defaults.
    """

    bed_type = serializers.ChoiceField(
        choices=["no_preference", "king", "queen", "twin"], default="no_preference"
    )
    floor = serializers.ChoiceField(
        choices=["no_preference", "high", "low"], default="no_preference"
    )
    smoking = serializers.BooleanField(default=False)
    accessible_room = serializers.BooleanField(default=False)
    marketing_emails = serializers.BooleanField(default=False)
    notes = serializers.CharField(max_length=500, allow_blank=True, default="")


class UserSerializer(serializers.ModelSerializer):
    """The signed-in user's own profile.

    Email, role and Stripe IDs are read-only here: email changes go through
    allauth (which re-checks uniqueness), and roles are changed by Admins only.
    """

    role = serializers.SerializerMethodField()
    preferences = PreferencesSerializer(required=False)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "phone",
            "preferences",
            "role",
            "date_joined",
        ]
        read_only_fields = ["id", "email", "role", "date_joined"]

    @extend_schema_field(OpenApiTypes.STR)
    def get_role(self, obj: User) -> str | None:
        """Return the role name, for example ``"Manager"``."""
        role = get_role(obj)
        return role.value if role else None

    def update(self, instance: User, validated_data: dict[str, Any]) -> User:
        """Update the profile, merging preferences so a PATCH can send one key."""
        preferences = validated_data.pop("preferences", None)
        if preferences is not None:
            instance.preferences = {**(instance.preferences or {}), **preferences}
        return super().update(instance, validated_data)

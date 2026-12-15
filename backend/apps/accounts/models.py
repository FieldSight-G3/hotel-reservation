"""The custom user model.

Users sign in with their email address; there is no username. Profile data
(phone, preferences) lives on the user row rather than in a separate table,
because every user has exactly one profile and it is read on almost every
request.

Other apps must point at this model through ``settings.AUTH_USER_MODEL``,
never by importing it directly into a ``ForeignKey``.
"""

from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

phone_validator = RegexValidator(
    # Digits with optional spaces, brackets and dashes; 7 to 15 digits in all (E.164 max).
    regex=r"^(?=(?:\D*\d){7,15}\D*$)\+?[0-9 ()-]+$",
    message="Enter a valid phone number, for example +1 555 123 4567.",
)


class UserManager(BaseUserManager["User"]):
    """Manager that creates users keyed on a lower-cased email address."""

    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email: str | None) -> str:
        """Strip and lower-case the whole address.

        Django's default only lower-cases the domain. Lower-casing the local
        part too is what makes "unique regardless of capitalization" hold.

        Args:
            email: The address as typed.

        Returns:
            The normalized address, or an empty string.

        """
        return (email or "").strip().lower()

    def get_by_natural_key(self, username: str | None) -> User:
        """Look a user up by email, ignoring case (used by Django's login)."""
        return self.get(email__iexact=self.normalize_email(username))

    def _create_user(self, email: str, password: str | None, **extra_fields: Any) -> User:
        if not email:
            raise ValueError("Users must have an email address.")
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra_fields: Any) -> User:
        """Create a regular user. A ``None`` password makes the password unusable."""
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(
        self, email: str, password: str | None = None, **extra_fields: Any
    ) -> User:
        """Create a superuser, who counts as an Admin everywhere."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields["is_staff"] is not True or extra_fields["is_superuser"] is not True:
            raise ValueError("A superuser must have is_staff=True and is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """A person who signs in: a guest, a hotel manager or an administrator.

    The role is not a field here; it is the user's Django group (see
    :mod:`apps.accounts.roles`).

    Attributes:
        email: Sign-in identifier. Always stored lower-case, and unique.
        phone: Optional contact number.
        preferences: Stay preferences, validated by the profile serializer.
        stripe_customer_id: Stripe customer ID, filled in by the payments app.
            Card data is never stored.

    """

    username = None
    email = models.EmailField("email address", unique=True)
    phone = models.CharField(max_length=32, blank=True, validators=[phone_validator])
    preferences = models.JSONField(default=dict, blank=True)
    stripe_customer_id = models.CharField(max_length=255, blank=True)

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()

    class Meta:
        ordering = ["email"]
        constraints = [
            # Together with unique=True this makes emails unique regardless of case,
            # even for rows written without going through save().
            models.CheckConstraint(
                condition=Q(email=Lower("email")), name="accounts_user_email_lowercase"
            ),
            models.UniqueConstraint(
                fields=["stripe_customer_id"],
                condition=~Q(stripe_customer_id=""),
                name="accounts_user_stripe_customer_id_unique",
            ),
        ]

    def __str__(self) -> str:
        """Return the email address."""
        return self.email

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Normalize the email before writing, so the lower-case constraint holds."""
        self.email = UserManager.normalize_email(self.email)
        super().save(*args, **kwargs)

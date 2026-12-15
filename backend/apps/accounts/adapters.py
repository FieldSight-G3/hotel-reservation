"""allauth adapters: closed-account errors and staff auto-promotion.

Staff auto-promotion: see :func:`grant_staff_admin`.

Closing an account (``DELETE /api/users/me/``) sets ``is_active=False`` and
keeps the row, so reservations and payments keep their guest. Out of the box
allauth refuses such sign-ins without saying why (a bare 401 for passwords,
``?error=unknown`` for GitHub). These adapters report an explicit
``account_closed`` code instead, which the Vue app turns into a message with
contact details for reopening the account.

The code is only revealed after the person has proved who they are (correct
password, or a successful GitHub sign-in), so it doesn't leak which emails
have accounts.
"""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from allauth.account.adapter import DefaultAccountAdapter
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.models import SocialLogin
from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponseRedirect

from .models import User
from .roles import Role, email_in_domains, set_role

logger = logging.getLogger(__name__)

ACCOUNT_CLOSED = "account_closed"
ACCOUNT_CLOSED_MESSAGE = "This account has been closed."


def _account_closed_error() -> ValidationError:
    return ValidationError(ACCOUNT_CLOSED_MESSAGE, code=ACCOUNT_CLOSED)


def _with_query(url: str, **params: str) -> str:
    """Return ``url`` with ``params`` added to (or replacing keys in) its query string."""
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query.update(params)
    return urlunsplit(parts._replace(query=urlencode(query)))


def grant_staff_admin(user: Any, sociallogin: SocialLogin) -> bool:
    """Give the Admin role to a new user whose staff email GitHub has verified.

    Staff domains come from ``settings.ADMIN_EMAIL_DOMAINS`` (empty by
    default, so this is off unless configured). The user's sign-in email must
    be in one of those domains **and** be marked verified by GitHub, because
    password sign-ups don't verify email ownership yet. Only the Willow Admin
    role is granted, never Django superuser.

    Args:
        user: The newly created user.
        sociallogin: The GitHub sign-in, carrying GitHub's email list.

    Returns:
        ``True`` if the user was made an Admin.

    """
    domains = settings.ADMIN_EMAIL_DOMAINS
    if not domains or not email_in_domains(user.email, domains):
        return False
    verified_by_github = {
        address.email.lower() for address in sociallogin.email_addresses if address.verified
    }
    if user.email.lower() not in verified_by_github:
        logger.info("Not promoting %s: GitHub has not verified that email.", user.email)
        return False
    set_role(user, Role.ADMIN)
    logger.warning(
        "Granted Admin to %s (GitHub-verified email in ADMIN_EMAIL_DOMAINS).", user.email
    )
    return True


class AccountAdapter(DefaultAccountAdapter):
    """Email/password sign-in with an explicit error for closed accounts."""

    def authenticate(self, request: HttpRequest, **credentials: Any) -> User | None:
        """Check credentials; refuse closed accounts with ``account_closed``.

        Raises:
            ValidationError: Code ``account_closed`` when the password is right
                but the account is inactive. allauth returns it as a 400 error.

        """
        user = super().authenticate(request, **credentials)
        if user is not None and not user.is_active:
            raise _account_closed_error()
        return user


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    """GitHub sign-in: closed-account errors and staff auto-promotion."""

    def save_user(self, request: HttpRequest, sociallogin: SocialLogin, form: Any = None) -> Any:
        """Create the account; make it Admin if GitHub verified a staff email.

        allauth calls this only when a GitHub sign-in creates a *new* account,
        so the role is granted once. A later demotion is not undone by signing
        in again. See :func:`grant_staff_admin`.
        """
        user = super().save_user(request, sociallogin, form)
        grant_staff_admin(user, sociallogin)
        return user

    def pre_social_login(self, request: HttpRequest, sociallogin: SocialLogin) -> None:
        """Send closed accounts back to the app with ``?error=account_closed``.

        Runs after GitHub has confirmed who the person is and before they are
        signed in.
        """
        user = sociallogin.user
        if sociallogin.is_existing and user is not None and not user.is_active:
            next_url = sociallogin.state.get("next") or "/"
            raise ImmediateHttpResponse(
                HttpResponseRedirect(
                    _with_query(next_url, error=ACCOUNT_CLOSED, error_process="login")
                )
            )

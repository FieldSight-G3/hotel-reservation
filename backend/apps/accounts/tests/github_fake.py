"""A fake GitHub for sign-in tests: no network, no real credentials.

allauth sends every GitHub call through
``DefaultSocialAccountAdapter.get_requests_session()``; tests swap that for
:class:`FakeGitHub`, which answers the token, profile and email endpoints.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import parse_qs, urlparse

import requests
from rest_framework.test import APIClient

AUTH = "/api/auth/browser/v1"
CALLBACK_PATH = "/api/accounts/github/login/callback/"

GITHUB_SETTINGS = {
    "github": {
        "SCOPE": ["user:email"],
        "APPS": [{"client_id": "test-client-id", "secret": "test-secret"}],
    }
}


class FakeResponse:
    """Just enough of ``requests.Response`` for allauth."""

    def __init__(self, status: int, payload: Any) -> None:
        self.status_code = status
        self._payload = payload
        self.headers = {"content-type": "application/json"}
        self.text = json.dumps(payload)
        self.content = self.text.encode()

    def json(self) -> Any:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


class FakeGitHub:
    """Stands in for a ``requests.Session`` talking to GitHub."""

    def __init__(
        self,
        login: str = "octo-guest",
        email: str | None = "octo@example.com",
        verified: bool = True,
        uid: int = 4242,
    ):
        self.profile = {"id": uid, "login": login, "name": "Octo Guest", "email": email}
        self.emails = (
            [{"email": email, "primary": True, "verified": verified, "visibility": "public"}]
            if email
            else []
        )
        self.calls: list[str] = []

    def __enter__(self) -> FakeGitHub:
        return self

    def __exit__(self, *exc: object) -> bool:
        return False

    def request(self, method: str, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append(url)
        if url.endswith("/login/oauth/access_token"):
            return FakeResponse(
                200, {"access_token": "gho_fake", "token_type": "bearer", "scope": "user:email"}
            )
        raise AssertionError(f"Unexpected GitHub call: {method} {url}")

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append(url)
        if url == "https://api.github.com/user":
            return FakeResponse(200, self.profile)
        if url == "https://api.github.com/user/emails":
            return FakeResponse(200, self.emails)
        raise AssertionError(f"Unexpected GitHub call: GET {url}")


def browser(host: str = "localhost:5173") -> APIClient:
    """A CSRF-enforcing client that talks to Django the way the Vite proxy does."""
    client = APIClient(enforce_csrf_checks=True, HTTP_HOST=host)
    client.get(f"{AUTH}/config")
    return client


def start_github_login(client: APIClient, next_path: str = "/profile") -> dict[str, str]:
    """Click "Continue with GitHub" and return the authorize URL's query params."""
    response = client.post(
        f"{AUTH}/auth/provider/redirect",
        {
            "provider": "github",
            "callback_url": f"/auth/callback?next={next_path}",
            "process": "login",
            "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
        },
    )
    assert response.status_code == 302, response.content
    location = urlparse(response["Location"])
    assert location.netloc == "github.com"
    return {key: values[0] for key, values in parse_qs(location.query).items()}


def return_from_github(client: APIClient, state: str, **extra: str) -> str:
    """Follow GitHub's redirect back to our callback; return where Django sends the browser."""
    params = {"code": "fake-code", "state": state, **extra}
    response = client.get(CALLBACK_PATH, params)
    assert response.status_code == 302, response.content
    return response["Location"]


def query_of(url: str) -> dict[str, str]:
    """Return a URL's query parameters as a flat dict."""
    return {key: values[0] for key, values in parse_qs(urlparse(url).query).items()}

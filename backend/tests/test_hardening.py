"""Tests voor de productie-instellingen: rate limiting en beveiligingsheaders."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app import ratelimit
from conftest import use_settings

BERICHT = {"messages": [{"role": "user", "content": "Hoi"}]}


@pytest.fixture(autouse=True)
def schone_tellers():
    ratelimit.reset()
    yield
    ratelimit.reset()


def _request(
    headers: dict[str, str] | None = None, client: tuple[str, int] | None = None
) -> Request:
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/chat",
        "headers": [
            (name.lower().encode(), waarde.encode()) for name, waarde in (headers or {}).items()
        ],
        "client": client,
    }
    return Request(scope)


def _chat(client: TestClient, **extra: object):
    return client.post("/api/chat", json=BERICHT, **extra)


# ---------------------------------------------------------------- rate limiting


def test_limit_returns_429_with_retry_after(test_client: TestClient, monkeypatch) -> None:
    use_settings(monkeypatch, rate_limit_per_minute=2)

    assert _chat(test_client).status_code == 200
    assert _chat(test_client).status_code == 200

    derde = _chat(test_client)

    assert derde.status_code == 429
    assert derde.headers["Retry-After"] == "60"
    assert "Te veel verzoeken" in derde.json()["detail"]


def test_zero_limit_disables_counter(test_client: TestClient, monkeypatch) -> None:
    use_settings(monkeypatch, rate_limit_per_minute=0)

    for _ in range(4):
        assert _chat(test_client).status_code == 200


def test_each_client_has_own_counter(test_client: TestClient, monkeypatch) -> None:
    use_settings(monkeypatch, rate_limit_per_minute=1)

    eerste = {"X-Forwarded-For": "1.1.1.1"}
    tweede = {"X-Forwarded-For": "2.2.2.2"}

    assert _chat(test_client, headers=eerste).status_code == 200
    assert _chat(test_client, headers=eerste).status_code == 429
    assert _chat(test_client, headers=tweede).status_code == 200


def test_key_uses_first_forwarded_address() -> None:
    request = _request({"x-forwarded-for": " 9.9.9.9 , 10.0.0.1"})
    assert ratelimit.client_key(request) == "9.9.9.9"


def test_key_falls_back_to_client_on_empty_header() -> None:
    request = _request({"x-forwarded-for": "   "}, client=("7.7.7.7", 1234))
    assert ratelimit.client_key(request) == "7.7.7.7"


def test_key_without_client() -> None:
    request = _request(client=None)
    assert ratelimit.client_key(request) == "onbekend"


def test_reset_clears_counter() -> None:
    ratelimit.reset()
    assert ratelimit._history == {}


# ---------------------------------------------------------------- headers


def test_security_headers_on_every_response(test_client: TestClient) -> None:
    response = test_client.get("/api/health")

    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "microphone=()" in response.headers["Permissions-Policy"]


def test_counter_expires_after_a_minute(test_client: TestClient, monkeypatch) -> None:
    use_settings(monkeypatch, rate_limit_per_minute=1)
    monkeypatch.setattr("app.ratelimit.time.monotonic", lambda: 1000.0)

    assert _chat(test_client).status_code == 200

    monkeypatch.setattr("app.ratelimit.time.monotonic", lambda: 1061.0)
    assert _chat(test_client).status_code == 200

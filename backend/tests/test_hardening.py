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
            (naam.lower().encode(), waarde.encode()) for naam, waarde in (headers or {}).items()
        ],
        "client": client,
    }
    return Request(scope)


def _chat(client: TestClient, **extra: object):
    return client.post("/api/chat", json=BERICHT, **extra)


# ---------------------------------------------------------------- rate limiting


def test_limiet_geeft_429_met_retry_after(test_client: TestClient, monkeypatch) -> None:
    use_settings(monkeypatch, rate_limit_per_minute=2)

    assert _chat(test_client).status_code == 200
    assert _chat(test_client).status_code == 200

    derde = _chat(test_client)

    assert derde.status_code == 429
    assert derde.headers["Retry-After"] == "60"
    assert "Te veel verzoeken" in derde.json()["detail"]


def test_limiet_nul_schakelt_de_teller_uit(test_client: TestClient, monkeypatch) -> None:
    use_settings(monkeypatch, rate_limit_per_minute=0)

    for _ in range(4):
        assert _chat(test_client).status_code == 200


def test_elke_client_heeft_een_eigen_teller(test_client: TestClient, monkeypatch) -> None:
    use_settings(monkeypatch, rate_limit_per_minute=1)

    eerste = {"X-Forwarded-For": "1.1.1.1"}
    tweede = {"X-Forwarded-For": "2.2.2.2"}

    assert _chat(test_client, headers=eerste).status_code == 200
    assert _chat(test_client, headers=eerste).status_code == 429
    assert _chat(test_client, headers=tweede).status_code == 200


def test_sleutel_gebruikt_eerste_forwarded_adres() -> None:
    request = _request({"x-forwarded-for": " 9.9.9.9 , 10.0.0.1"})
    assert ratelimit.client_sleutel(request) == "9.9.9.9"


def test_sleutel_valt_terug_op_client_bij_lege_header() -> None:
    request = _request({"x-forwarded-for": "   "}, client=("7.7.7.7", 1234))
    assert ratelimit.client_sleutel(request) == "7.7.7.7"


def test_sleutel_zonder_client() -> None:
    request = _request(client=None)
    assert ratelimit.client_sleutel(request) == "onbekend"


def test_reset_maakt_de_teller_leeg() -> None:
    ratelimit.reset()
    assert ratelimit._geschiedenis == {}


# ---------------------------------------------------------------- headers


def test_beveiligingsheaders_staan_op_elke_respons(test_client: TestClient) -> None:
    response = test_client.get("/api/health")

    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "microphone=()" in response.headers["Permissions-Policy"]


def test_teller_vervalt_na_een_minuut(test_client: TestClient, monkeypatch) -> None:
    use_settings(monkeypatch, rate_limit_per_minute=1)
    monkeypatch.setattr("app.ratelimit.time.monotonic", lambda: 1000.0)

    assert _chat(test_client).status_code == 200

    monkeypatch.setattr("app.ratelimit.time.monotonic", lambda: 1061.0)
    assert _chat(test_client).status_code == 200

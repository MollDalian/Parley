"""Testfixtures: een neppe Ollama-server, een tijdelijke database en een TestClient."""

from __future__ import annotations

import asyncio
import dataclasses
import json
import shutil
import threading
import time
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import db
from app.config import settings as real_settings
from app.db import get_session, upgrade_database
from app.main import app

MODEL = "llama3.2"
DELTAS = ["Hallo", " vanaf", " de testserver."]
FINAL_TEXT = "".join(DELTAS)


class FakeOllama:
    """Bootst Ollama's /api/tags en /api/chat na, inclusief NDJSON-stream."""

    def __init__(self) -> None:
        self.models = [MODEL, "qwen2.5:7b"]
        self.last_payload: dict | None = None
        self.delay = 0.005
        # Foutmodi voor de tests
        self.tags_status = 200
        self.chat_status = 200
        self.chat_lines: list[bytes] | None = None
        self.delay_before_first = 0.0
        self.embed_status = 200
        self.embed_raw: bytes | None = None
        self.embed_tekort = False
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        if self._httpd is None:
            raise RuntimeError("FakeOllama is niet gestart")
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}"

    def start(self) -> None:
        self._httpd = _StilleServer(("127.0.0.1", 0), partial(_Handler, fake=self))
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)


class _StilleServer(ThreadingHTTPServer):
    """Server die afgebroken verbindingen (timeout-tests) niet luidruchtig meldt."""

    def handle_error(self, request, client_address) -> None:
        pass


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def __init__(self, *args, fake: FakeOllama, **kwargs) -> None:
        self.fake = fake
        super().__init__(*args, **kwargs)

    def log_message(self, *args) -> None:  # geen testlawaai
        pass

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/api/tags":
            if self.fake.tags_status != 200:
                self._json(self.fake.tags_status, {"error": "serverfout"})
                return
            self._json(200, {"models": [{"name": name} for name in self.fake.models]})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path == "/api/embed":
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length) or b"{}")

            if self.fake.embed_status != 200:
                self._json(self.fake.embed_status, {"error": "stuk"})
                return

            if self.fake.embed_raw is not None:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(self.fake.embed_raw)))
                self.end_headers()
                self.wfile.write(self.fake.embed_raw)
                return

            invoer = payload.get("input") or []
            if isinstance(invoer, str):
                invoer = [invoer]
            if self.fake.embed_tekort:
                invoer = invoer[: max(len(invoer) - 1, 0)]

            self._json(
                200,
                {"embeddings": [[float(len(text) % 5), 1.0, 0.0] for text in invoer]},
            )
            return

        if self.path != "/api/chat":
            self._json(404, {"error": "not found"})
            return

        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        self.fake.last_payload = payload
        model = payload.get("model", "")

        if model not in self.fake.models:
            self._json(404, {"error": f"model '{model}' not found, try pulling it first"})
            return

        if self.fake.chat_status != 200:
            self._json(self.fake.chat_status, {"error": "serverfout"})
            return

        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()

        if self.fake.delay_before_first:
            time.sleep(self.fake.delay_before_first)

        # Expliciete regels: lege regels, kapotte JSON en error-chunks testen.
        if self.fake.chat_lines is not None:
            for raw in self.fake.chat_lines:
                self.wfile.write(raw + b"\n")
                self.wfile.flush()
                time.sleep(self.fake.delay)
            return

        for part in DELTAS:
            chunk = {
                "model": model,
                "message": {"role": "assistant", "content": part},
                "done": False,
            }
            self.wfile.write((json.dumps(chunk) + "\n").encode())
            self.wfile.flush()
            time.sleep(self.fake.delay)

        final = {
            "model": model,
            "message": {"role": "assistant", "content": ""},
            "done": True,
            "eval_count": 12,
            "prompt_eval_count": 8,
            "total_duration": 123_456_789,
        }
        self.wfile.write((json.dumps(final) + "\n").encode())
        self.wfile.flush()


@pytest.fixture()
def werkmap() -> Path:
    """Tijdelijke map binnen de repo.

    Bewust geen tmp_path: dat maakt mappen met mode 0o700, wat op sommige
    (sandbox-)Windows-omgevingen niet beschrijfbaar blijkt.
    """
    basis = Path(__file__).resolve().parent / "_werk"
    basis.mkdir(exist_ok=True)
    map_ = basis / uuid4().hex
    map_.mkdir()
    yield map_
    shutil.rmtree(map_, ignore_errors=True)


@pytest.fixture()
def fake_ollama(monkeypatch) -> FakeOllama:
    server = FakeOllama()
    server.start()
    # Alle modules die naar Ollama praten wijzen naar de nep-server.
    use_settings(monkeypatch, ollama_base_url=server.base_url)
    yield server
    server.stop()


def use_settings(monkeypatch: pytest.MonkeyPatch, **overrides: Any) -> None:
    """Vervangt de app-settings zonder de echte .env aan te raken."""
    patched = dataclasses.replace(real_settings, **overrides)
    monkeypatch.setattr("app.main.settings", patched)
    # De provider- en ratelimit-laag lezen hun eigen verwijzing naar settings.
    monkeypatch.setattr("app.providers.settings", patched)
    monkeypatch.setattr("app.ratelimit.settings", patched)
    monkeypatch.setattr("app.embeddings.settings", patched)
    monkeypatch.setattr("app.ocr.settings", patched)


@pytest.fixture()
def db_fabriek(werkmap, monkeypatch) -> async_sessionmaker:
    """Eigen SQLite-database per test, zodat tests elkaar niet beïnvloeden."""
    url = f"sqlite+aiosqlite:///{(werkmap / 'test.db').as_posix()}"
    upgrade_database(url)
    engine = create_async_engine(url)

    fabriek = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(db, "session_factory", fabriek)

    yield fabriek
    asyncio.run(engine.dispose())


@pytest.fixture()
def test_client(fake_ollama, monkeypatch, db_fabriek) -> TestClient:
    use_settings(monkeypatch, ollama_base_url=fake_ollama.base_url, ollama_model=MODEL)

    async def _sessie():
        async with db_fabriek() as session:
            yield session

    app.dependency_overrides[get_session] = _sessie
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()

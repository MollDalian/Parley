"""Testfixtures: een neppe Ollama-server en een TestClient met aangepaste settings."""

from __future__ import annotations

import dataclasses
import json
import threading
import time
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from app.config import settings as real_settings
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
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        if self._httpd is None:
            raise RuntimeError("FakeOllama is niet gestart")
        host, port = self._httpd.server_address[:2]
        return f"http://{host}:{port}"

    def start(self) -> None:
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Handler, fake=self))
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)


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
            self._json(200, {"models": [{"name": name} for name in self.fake.models]})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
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

        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()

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
def fake_ollama() -> FakeOllama:
    server = FakeOllama()
    server.start()
    yield server
    server.stop()


def use_settings(monkeypatch: pytest.MonkeyPatch, **overrides) -> None:
    """Vervangt de app-settings zonder de echte .env aan te raken."""
    patched = dataclasses.replace(real_settings, **overrides)
    monkeypatch.setattr("app.main.settings", patched)


@pytest.fixture()
def test_client(fake_ollama, monkeypatch) -> TestClient:
    use_settings(monkeypatch, ollama_base_url=fake_ollama.base_url, ollama_model=MODEL)
    with TestClient(app) as client:
        yield client

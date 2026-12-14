import json
import sys
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Iterator

import pytest

from scripts import smoke_api
from scripts.smoke_api import SmokeError, check_api


class MockHandler(BaseHTTPRequestHandler):
    fail_ready = False
    invalid_cards = False

    def do_GET(self) -> None:
        if self.path == "/health/ready" and self.fail_ready:
            self.send_error(503)
            return
        payload = {
            "/health/live": {"status": "ok"},
            "/health/ready": {"status": "ok"},
            "/cards?limit=1": [] if self.invalid_cards else {"items": [], "next_cursor": None},
            "/tags?limit=1": [],
            "/collections?limit=1": {"items": [], "total": 0, "limit": 1, "offset": 0},
        }.get(self.path)
        if payload is None:
            self.send_error(404)
            return
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass


@contextmanager
def mock_api(*, fail_ready: bool = False, invalid_cards: bool = False) -> Iterator[str]:
    handler_type = type("TestHandler", (MockHandler,), {"fail_ready": fail_ready, "invalid_cards": invalid_cards})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler_type)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=3)


def test_smoke_accepts_working_api() -> None:
    with mock_api() as url:
        assert len(check_api(url)) == 5


def test_smoke_rejects_unready_database() -> None:
    with mock_api(fail_ready=True) as url:
        with pytest.raises(SmokeError, match="health/ready"):
            check_api(url)


def test_smoke_rejects_invalid_card_response() -> None:
    with mock_api(invalid_cards=True) as url:
        with pytest.raises(SmokeError, match="items array"):
            check_api(url)


def test_smoke_wraps_connection_reset(monkeypatch: pytest.MonkeyPatch) -> None:
    def raise_reset(*args: object, **kwargs: object) -> None:
        raise ConnectionResetError(104, "Connection reset by peer")

    monkeypatch.setattr(smoke_api, "urlopen", raise_reset)
    with pytest.raises(SmokeError, match="Connection reset by peer"):
        check_api("http://127.0.0.1:8000")


def test_smoke_retries_connection_reset(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    attempts = 0

    def retry_then_succeed(base_url: str, timeout: float) -> list[str]:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise SmokeError("/health/live: connection reset")
        return ["/health/live", "/health/ready"]

    monkeypatch.setattr(smoke_api, "check_api", retry_then_succeed)
    monkeypatch.setattr(smoke_api.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(sys, "argv", ["smoke_api.py", "--attempts", "3", "--delay", "0"])

    assert smoke_api.main() == 0
    assert attempts == 2
    assert "WAIT 1/3" in capsys.readouterr().out


def test_smoke_fails_after_max_attempts(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    def always_fail(base_url: str, timeout: float) -> list[str]:
        raise SmokeError("/health/live: connection reset")

    monkeypatch.setattr(smoke_api, "check_api", always_fail)
    monkeypatch.setattr(smoke_api.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(sys, "argv", ["smoke_api.py", "--attempts", "3", "--delay", "0"])

    assert smoke_api.main() == 1
    assert "FAIL after 3 attempts" in capsys.readouterr().out

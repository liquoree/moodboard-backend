import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Iterator

import pytest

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

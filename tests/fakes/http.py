"""Serveur HTTP local qui répond une réponse fixée et garde les requêtes reçues."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


@dataclass
class Received:
    method: str
    path: str
    headers: dict[str, str]
    body: bytes


@dataclass
class CannedServer:
    url: str
    status: int = 200
    body: bytes = b"{}"
    requests: list[Received] = field(default_factory=list)


@contextmanager
def canned_http_server() -> Iterator[CannedServer]:
    """Écoute sur 127.0.0.1 (port libre) ; `status` et `body` se règlent pendant le test."""
    state = CannedServer(url="")

    class Handler(BaseHTTPRequestHandler):
        def _answer(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            state.requests.append(
                Received(self.command, self.path, dict(self.headers), self.rfile.read(length))
            )
            self.send_response(state.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(state.body)))
            self.end_headers()
            self.wfile.write(state.body)

        do_GET = do_POST = do_PUT = _answer  # noqa: N815 - noms imposés par BaseHTTPRequestHandler

        def log_message(self, *_args: object) -> None:  # silence des journaux d'accès
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    state.url = f"http://127.0.0.1:{server.server_address[1]}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield state
    finally:
        server.shutdown()
        server.server_close()

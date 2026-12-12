"""Serveur TCP local qui répond une ligne fixe à chaque connexion (faux Redis, service lent)."""

from __future__ import annotations

import socket
import threading
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def line_server(
    answer: bytes, delay: float = 0.0, *, authentication: tuple[bytes, bytes] | None = None
) -> Iterator[int]:
    """Écoute sur 127.0.0.1 (port libre choisi par le système) ; rend le port."""
    server = socket.create_server(("127.0.0.1", 0))
    server.settimeout(0.2)
    stop = threading.Event()

    def serve() -> None:
        while not stop.is_set():
            try:
                client, _ = server.accept()
            except TimeoutError:
                continue
            with client:
                if not _accept(client, authentication):
                    continue
                if stop.wait(delay):
                    return
                client.sendall(answer)

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        yield server.getsockname()[1]
    finally:
        stop.set()
        thread.join(timeout=2)
        server.close()


def _accept(client: socket.socket, authentication: tuple[bytes, bytes] | None) -> bool:
    if authentication is None:
        client.recv(64)
        return True
    request, response = authentication
    with client.makefile("rb") as stream:
        if stream.read(len(request)) != request:
            return False
        client.sendall(response)
        return response.startswith(b"+OK") and stream.readline(64) == b"PING\r\n"

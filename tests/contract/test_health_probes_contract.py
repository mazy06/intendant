"""Sondes de santé contre de vrais services locaux : réponse bornée, jamais d'exception."""

from __future__ import annotations

import os
import shutil
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from intendant.bootstrap.services import build_pack_services
from intendant.organisation.infrastructure.health import PackHealthProbe
from intendant.socle.sante.infrastructure.probes import (
    HttpProbe,
    InvalidProbeAddressError,
    PostgresProbe,
    RedisProbe,
)
from tests.fakes.tcp import line_server

pytestmark = pytest.mark.contract

DATABASE_URL = os.environ.get("INTENDANT_TEST_DATABASE_URL")
DEMO_PACK = Path(__file__).resolve().parents[2] / "packs" / "exemple-groupe"


@contextmanager
def http_server(status: int) -> Iterator[str]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(status)
            self.end_headers()

        def log_message(self, *_: object) -> None:
            """Silencieux."""

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/api/public/health"
    finally:
        server.shutdown()
        server.server_close()


def test_redis_answering_pong_is_available() -> None:
    with line_server(b"+PONG\r\n") as port:
        assert RedisProbe.from_url(f"redis://127.0.0.1:{port}").check()


@pytest.mark.parametrize(("reply", "available"), [(b"+OK\r\n", True), (b"-WRONGPASS\r\n", False)])
def test_redis_probe_authenticates_with_the_credentials_in_the_url(
    reply: bytes, *, available: bool
) -> None:
    auth = b"*3\r\n$4\r\nAUTH\r\n$5\r\nprobe\r\n$10\r\npass@local\r\n"
    with line_server(b"+PONG\r\n", authentication=(auth, reply)) as port:
        probe = RedisProbe.from_url(f"redis://probe:pass%40local@127.0.0.1:{port}", timeout=0.2)
        assert "pass@local" not in repr(probe)
        assert probe.check() is available


@pytest.mark.parametrize("answer", [b"-NOAUTH Authentication required.\r\n", b""])
def test_redis_refusing_ping_is_unavailable(answer: bytes) -> None:
    with line_server(answer) as port:
        assert not RedisProbe.from_url(f"redis://127.0.0.1:{port}").check()


def test_slow_redis_is_unavailable_within_the_timeout() -> None:
    with line_server(b"+PONG\r\n", delay=2) as port:
        started = time.monotonic()
        assert not RedisProbe.from_url(f"redis://127.0.0.1:{port}", timeout=0.2).check()
        assert time.monotonic() - started < 1.5


def test_unreachable_redis_is_unavailable() -> None:
    assert not RedisProbe.from_url("redis://127.0.0.1:9").check()


@pytest.mark.parametrize("url", ["http://127.0.0.1:6379", "redis://", "redis://h:port"])
def test_malformed_redis_address_is_refused_at_startup(url: str) -> None:
    with pytest.raises(InvalidProbeAddressError):
        RedisProbe.from_url(url)


@pytest.mark.parametrize(("status", "available"), [(200, True), (204, True), (503, False)])
def test_http_service_is_available_only_on_success(status: int, *, available: bool) -> None:
    with http_server(status) as url:
        assert HttpProbe("langfuse", url).check() is available


def test_unreachable_http_service_is_unavailable() -> None:
    assert not HttpProbe("langfuse", "http://127.0.0.1:9/api/public/health").check()


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://hote/x", "http://"])
def test_non_http_address_is_refused_at_startup(url: str) -> None:
    with pytest.raises(InvalidProbeAddressError):
        HttpProbe("langfuse", url)


def test_unreachable_postgres_is_unavailable() -> None:
    assert not PostgresProbe("postgresql://intendant@127.0.0.1:9/intendant", timeout=1).check()


@pytest.mark.skipif(not DATABASE_URL, reason="INTENDANT_TEST_DATABASE_URL absent")
def test_reachable_postgres_is_available() -> None:
    assert DATABASE_URL is not None
    assert PostgresProbe(DATABASE_URL).check()


def test_pack_probe_follows_the_pack(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, pack, ignore=shutil.ignore_patterns(".intendant"))
    probe = PackHealthProbe(build_pack_services(pack, {"OTEL_SDK_DISABLED": "true"}).resolve)
    assert probe.check()

    (pack / "pack.yaml").unlink()

    assert not probe.check()

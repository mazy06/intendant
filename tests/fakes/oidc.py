"""Faux fournisseur OIDC : une paire de clés RSA, ses clés publiques servies en JWKS sur
127.0.0.1, et des jetons d'accès signés à la demande (valides ou piégés)."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

ISSUER = "http://localhost:8080/realms/intendant"
AUDIENCE = "intendant-api"
KEY_ID = "cle-de-test"


def private_key(name: str = KEY_ID) -> rsa.RSAPrivateKey:
    """Une clé par nom, la même à chaque appel (génération coûteuse)."""
    return _generated(name)


@cache
def _generated(_name: str) -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@dataclass(frozen=True)
class FakeProvider:
    jwks_url: str

    def token(
        self,
        email: str | None,
        *,
        subject: str = "0b6f3c1e-1111-4a8e-9a3e-000000000001",
        signing_key: str = KEY_ID,
        **overrides: Any,
    ) -> str:
        now = int(time.time())
        claims: dict[str, Any] = {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": subject,
            "email": email,
            "email_verified": True,
            "iat": now,
            "exp": now + 300,
        }
        claims.update(overrides)
        claims = {k: v for k, v in claims.items() if v is not None}
        return jwt.encode(
            claims, private_key(signing_key), algorithm="RS256", headers={"kid": KEY_ID}
        )


@contextmanager
def fake_provider() -> Iterator[FakeProvider]:
    public = json.loads(RSAAlgorithm.to_jwk(private_key().public_key()))
    body = json.dumps({"keys": [public | {"kid": KEY_ID, "use": "sig", "alg": "RS256"}]}).encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: object) -> None:
            """Silencieux."""

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield FakeProvider(f"http://127.0.0.1:{server.server_address[1]}/certs")
    finally:
        server.shutdown()
        server.server_close()


def oidc_env(provider: FakeProvider) -> dict[str, str]:
    return {
        "INTENDANT_OIDC_ISSUER": ISSUER,
        "INTENDANT_OIDC_JWKS_URL": provider.jwks_url,
        "INTENDANT_OIDC_AUDIENCE": AUDIENCE,
    }

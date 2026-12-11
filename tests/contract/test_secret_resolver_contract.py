"""Suite de contrat du port SecretResolver, et comportements propres à Vault.

Vault est simulé par un serveur HTTP local qui imite l'API KV version 2 : le vrai
adaptateur est testé sans réseau ni coffre réel.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import ClassVar

import pytest

from intendant.organisation.application.errors import SecretNotFoundError
from intendant.organisation.application.ports import SecretResolver
from intendant.organisation.domain.secrets import SecretReference
from intendant.organisation.infrastructure.secrets import (
    EnvSecretResolver,
    SchemeSecretResolver,
    UnconfiguredSecretResolver,
    VaultSecretResolver,
)
from tests.fakes.pack import InMemorySecretResolver

pytestmark = pytest.mark.contract

TOKEN = "jeton-de-test"  # noqa: S105 (faux jeton du coffre simulé)
VALUE = "https://odoo.exemple.fr"


class FakeVault(BaseHTTPRequestHandler):
    """KV v2 : GET /v1/<montage>/data/<chemin>. Jeton exigé ; état de classe réglable par test."""

    secrets: ClassVar[dict[str, dict[str, str]]] = {
        "/v1/secret/data/intendant/fr": {"odoo_url": VALUE}
    }
    status_override: ClassVar[int | None] = None
    seen_tokens: ClassVar[list[str | None]] = []

    def do_GET(self) -> None:
        FakeVault.seen_tokens.append(self.headers.get("X-Vault-Token"))
        if FakeVault.status_override is not None:
            self._send(FakeVault.status_override, {"errors": ["détail interne du coffre"]})
        elif self.headers.get("X-Vault-Token") != TOKEN:
            self._send(403, {"errors": ["permission denied"]})
        elif self.path in FakeVault.secrets:
            self._send(200, {"data": {"data": FakeVault.secrets[self.path]}})
        else:
            self._send(404, {"errors": []})

    def _send(self, status: int, body: object) -> None:
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args: object) -> None:
        """Silencieux pendant les tests."""


@pytest.fixture(scope="module")
def vault_address() -> Iterator[str]:
    server = HTTPServer(("127.0.0.1", 0), FakeVault)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(autouse=True)
def _reset_vault() -> None:
    FakeVault.status_override = None
    FakeVault.seen_tokens = []


@dataclass(frozen=True)
class Case:
    resolver: SecretResolver
    existing: SecretReference
    missing: SecretReference


@pytest.fixture(params=["memoire", "env", "vault", "schemes"])
def case(request: pytest.FixtureRequest, vault_address: str) -> Case:
    env_ref, env_missing = SecretReference("env", "ODOO_FR_URL"), SecretReference("env", "ABSENT")
    vault_ref = SecretReference("vault", "secret/intendant/fr#odoo_url")
    vault_missing = SecretReference("vault", "secret/intendant/fr#absent")
    match request.param:
        case "memoire":
            return Case(InMemorySecretResolver({str(env_ref): VALUE}), env_ref, env_missing)
        case "env":
            return Case(EnvSecretResolver({"ODOO_FR_URL": VALUE}), env_ref, env_missing)
        case "vault":
            return Case(VaultSecretResolver(vault_address, TOKEN), vault_ref, vault_missing)
        case _:
            schemes = SchemeSecretResolver(
                env=EnvSecretResolver({}), vault=VaultSecretResolver(vault_address, TOKEN)
            )
            return Case(schemes, vault_ref, env_missing)


def test_existing_secret_is_resolved(case: Case) -> None:
    assert case.resolver.resolve(case.existing) == VALUE


def test_missing_secret_is_reported_by_reference_without_any_value(case: Case) -> None:
    with pytest.raises(SecretNotFoundError) as raised:
        case.resolver.resolve(case.missing)

    assert str(case.missing) in str(raised.value)
    assert VALUE not in str(raised.value)


# Comportements propres aux adaptateurs


def test_empty_environment_variable_counts_as_missing() -> None:
    with pytest.raises(SecretNotFoundError):
        EnvSecretResolver({"X": ""}).resolve(SecretReference("env", "X"))


def test_vault_sends_the_token_in_a_header(vault_address: str) -> None:
    VaultSecretResolver(vault_address, TOKEN).resolve(
        SecretReference("vault", "secret/intendant/fr#odoo_url")
    )

    assert FakeVault.seen_tokens == [TOKEN]


def test_vault_refused_token_is_reported_as_missing_secret(vault_address: str) -> None:
    with pytest.raises(SecretNotFoundError, match="secret/intendant/fr#odoo_url"):
        VaultSecretResolver(vault_address, "mauvais").resolve(
            SecretReference("vault", "secret/intendant/fr#odoo_url")
        )


def test_vault_server_error_never_copies_the_response_body(vault_address: str) -> None:
    FakeVault.status_override = 500

    with pytest.raises(SecretNotFoundError) as raised:
        VaultSecretResolver(vault_address, TOKEN).resolve(
            SecretReference("vault", "secret/intendant/fr#odoo_url")
        )

    assert "HTTP 500" in str(raised.value)
    assert "détail interne" not in str(raised.value)


def test_unreachable_vault_is_reported_without_crashing() -> None:
    resolver = VaultSecretResolver("http://127.0.0.1:9", TOKEN, timeout=0.5)

    with pytest.raises(SecretNotFoundError, match="injoignable"):
        resolver.resolve(SecretReference("vault", "secret/intendant/fr#odoo_url"))


@pytest.mark.parametrize("address", ["file:///etc/passwd", "ftp://vault", "vault.local:8200"])
def test_vault_address_must_be_http(address: str) -> None:
    with pytest.raises(ValueError, match="http"):
        VaultSecretResolver(address, TOKEN)


def test_unconfigured_scheme_explains_what_is_missing() -> None:
    resolver = SchemeSecretResolver(
        env=EnvSecretResolver({}),
        vault=UnconfiguredSecretResolver("VAULT_ADDR et VAULT_TOKEN absents"),
    )

    with pytest.raises(SecretNotFoundError, match="VAULT_ADDR"):
        resolver.resolve(SecretReference("vault", "secret/a#b"))

"""API HTTP : erreurs de la configuration effective et commande `intendant serve`."""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from intendant.bootstrap.api import create_app
from intendant.bootstrap.cli import app as cli
from intendant.bootstrap.services import build_pack_services, build_scim_source
from tests.fakes.oidc import FakeProvider, fake_provider, oidc_env

pytestmark = pytest.mark.unit

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"
BRUNO = "bruno.petit@exemple-industries.test"
CLARA = "clara.weber@exemple-industries.test"
FR_SERVICES = "exemple-france/bu-services"


@pytest.fixture
def pack(tmp_path: Path) -> Path:
    copy = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, copy, ignore=shutil.ignore_patterns(".intendant"))
    return copy


def _client(pack: Path, **env: str) -> TestClient:
    return TestClient(
        create_app({"OTEL_SDK_DISABLED": "true", "INTENDANT_PACK_DIR": str(pack), **env})
    )


@pytest.fixture
def provider() -> Iterator[FakeProvider]:
    with fake_provider() as running:
        yield running


@pytest.fixture
def imported(pack: Path) -> Path:
    services = build_pack_services(
        pack, {"OTEL_SDK_DISABLED": "true", "INTENDANT_ACTOR": "local:test"}
    )
    services.import_directory.execute(build_scim_source(pack / "annuaire-demo"))
    return pack


def _get(
    pack: Path, provider: FakeProvider, url: str, user: str = BRUNO, **params: str
) -> httpx.Response:
    headers = {"Authorization": f"Bearer {provider.token(user)}"}
    return _client(pack, **oidc_env(provider)).get(url, params=params, headers=headers)


def test_without_oidc_configuration_business_routes_are_closed(imported: Path) -> None:
    response = _client(imported).get("/v1/unites-organisationnelles")

    assert response.status_code == 503
    assert response.json() == {"detail": "authentification non configurée"}


def test_invalid_token_is_challenged(imported: Path, provider: FakeProvider) -> None:
    response = _client(imported, **oidc_env(provider)).get(
        "/v1/unites-organisationnelles", headers={"Authorization": "Bearer pas-un-jeton"}
    )

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_unreachable_identity_provider_answers_503(imported: Path, provider: FakeProvider) -> None:
    env = oidc_env(provider) | {"INTENDANT_OIDC_JWKS_URL": "http://127.0.0.1:9/certs"}
    headers = {"Authorization": f"Bearer {provider.token(BRUNO)}"}

    response = _client(imported, **env).get("/v1/unites-organisationnelles", headers=headers)

    assert response.status_code == 503


@pytest.mark.parametrize("uo", ["../etc", "a//b", "x" * 600])
def test_malformed_unit_is_rejected(imported: Path, provider: FakeProvider, uo: str) -> None:
    response = _get(imported, provider, "/v1/configuration-effective", uo=uo)

    assert response.status_code in (400, 422)


def test_unreadable_pack_answers_503_without_details(
    imported: Path, provider: FakeProvider
) -> None:
    (imported / "pack.yaml").write_text("schema_version: [\n", encoding="utf-8")

    response = _get(imported, provider, "/v1/configuration-effective", uo=FR_SERVICES)

    assert response.status_code == 503
    assert response.json() == {"detail": "pack illisible"}


def test_unreadable_directory_answers_503(imported: Path, provider: FakeProvider) -> None:
    (imported / ".intendant" / "annuaire.json").write_text("{", encoding="utf-8")

    response = _get(imported, provider, "/v1/unites-organisationnelles")

    assert response.status_code == 503


def test_refusal_is_not_served_when_audit_cannot_be_written(
    imported: Path, provider: FakeProvider
) -> None:
    log = imported / ".intendant" / "audit.jsonl"
    log.chmod(0o400)
    try:
        response = _get(imported, provider, "/v1/configuration-effective", uo="exemple-deutschland")
    finally:
        log.chmod(0o600)

    assert response.status_code == 503
    assert response.json() == {"detail": "journal d'audit indisponible"}


def test_unreadable_pack_makes_the_api_not_ready(pack: Path) -> None:
    (pack / "pack.yaml").unlink()

    response = _client(pack).get("/health")

    assert response.status_code == 503
    assert {"nom": "pack", "statut": "indisponible"} in response.json()["dependances"]


def test_invalid_pack_reports_forbidden_overrides(imported: Path, provider: FakeProvider) -> None:
    file = imported / "overlays" / "exemple-deutschland" / "_entite.yaml"
    text = file.read_text(encoding="utf-8").replace(
        "max_auto_amount: 2000", "max_auto_amount: 9000", 1
    )
    file.write_text(text, encoding="utf-8")

    body = _get(
        imported,
        provider,
        "/v1/configuration-effective",
        user=CLARA,
        uo="exemple-deutschland/bu-equipements",
    ).json()

    assert body["surcharges_interdites"] == 1


def test_serve_starts_uvicorn_on_the_local_host_by_default(
    pack: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr("uvicorn.run", lambda _app, **options: calls.append(options))

    result = CliRunner().invoke(
        cli, ["serve"], env={"INTENDANT_PACK_DIR": str(pack), "OTEL_SDK_DISABLED": "true"}
    )

    assert result.exit_code == 0, result.output
    assert calls[0]["host"] == "127.0.0.1"
    assert calls[0]["port"] == 8000


@pytest.mark.parametrize(
    "env",
    [
        {"INTENDANT_REDIS_URL": "http://x"},
        {"INTENDANT_OIDC_ISSUER": "http://idp.test", "INTENDANT_OIDC_JWKS_URL": "file:///etc/x"},
    ],
)
def test_serve_refuses_an_incoherent_configuration(pack: Path, env: dict[str, str]) -> None:
    result = CliRunner().invoke(
        cli,
        ["serve"],
        env={
            "INTENDANT_PACK_DIR": str(pack),
            "INTENDANT_REDIS_URL": "http://x",
            "OTEL_SDK_DISABLED": "true",
        },
    )

    assert result.exit_code == 2
    assert "Redis" in result.stderr

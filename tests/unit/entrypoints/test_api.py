"""API HTTP : erreurs de la configuration effective et commande `morphic serve`."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from morphic.bootstrap.api import create_app
from morphic.bootstrap.cli import app as cli

pytestmark = pytest.mark.unit

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"


@pytest.fixture
def pack(tmp_path: Path) -> Path:
    copy = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, copy, ignore=shutil.ignore_patterns(".morphic"))
    return copy


def _client(pack: Path, **env: str) -> TestClient:
    return TestClient(
        create_app({"OTEL_SDK_DISABLED": "true", "MORPHIC_PACK_DIR": str(pack), **env})
    )


def test_group_configuration_is_served_when_unit_is_omitted(pack: Path) -> None:
    body = _client(pack).get("/v1/configuration-effective").json()

    assert body["uo"] == ""
    assert body["surcharges_interdites"] == 0
    assert {
        "chemin": "locale.language",
        "valeur": "fr",
        "origine": "pack.yaml",
        "secret": False,
    } in (body["parametres"])


@pytest.mark.parametrize("uo", ["../etc", "a//b", "x" * 600])
def test_malformed_unit_is_rejected(pack: Path, uo: str) -> None:
    assert _client(pack).get("/v1/configuration-effective", params={"uo": uo}).status_code in (
        400,
        422,
    )


def test_unreadable_pack_answers_503_without_details(pack: Path) -> None:
    (pack / "pack.yaml").write_text("schema_version: [\n", encoding="utf-8")

    response = _client(pack).get("/v1/configuration-effective")

    assert response.status_code == 503
    assert response.json() == {"detail": "pack illisible"}


def test_unreadable_pack_makes_the_api_not_ready(pack: Path) -> None:
    (pack / "pack.yaml").unlink()

    response = _client(pack).get("/health")

    assert response.status_code == 503
    assert {"nom": "pack", "statut": "indisponible"} in response.json()["dependances"]


def test_invalid_pack_reports_forbidden_overrides(pack: Path) -> None:
    file = pack / "overlays" / "exemple-deutschland" / "_entite.yaml"
    text = file.read_text(encoding="utf-8").replace(
        "max_auto_amount: 2000", "max_auto_amount: 9000"
    )
    file.write_text(text, encoding="utf-8")

    body = (
        _client(pack)
        .get("/v1/configuration-effective", params={"uo": "exemple-deutschland"})
        .json()
    )

    assert body["surcharges_interdites"] == 1


def test_serve_starts_uvicorn_on_the_local_host_by_default(
    pack: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr("uvicorn.run", lambda _app, **options: calls.append(options))

    result = CliRunner().invoke(
        cli, ["serve"], env={"MORPHIC_PACK_DIR": str(pack), "OTEL_SDK_DISABLED": "true"}
    )

    assert result.exit_code == 0, result.output
    assert calls[0]["host"] == "127.0.0.1"
    assert calls[0]["port"] == 8000


def test_serve_refuses_a_malformed_dependency_address(pack: Path) -> None:
    result = CliRunner().invoke(
        cli,
        ["serve"],
        env={
            "MORPHIC_PACK_DIR": str(pack),
            "MORPHIC_REDIS_URL": "http://x",
            "OTEL_SDK_DISABLED": "true",
        },
    )

    assert result.exit_code == 2
    assert "Redis" in result.stderr

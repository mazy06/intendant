"""Commande `intendant pack` sur le pack de démonstration (tranche complète)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from intendant.bootstrap.cli import app

pytestmark = pytest.mark.unit

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"
runner = CliRunner()


def test_validate_demo_pack_succeeds() -> None:
    result = runner.invoke(app, ["pack", "validate", str(DEMO_PACK)])

    assert result.exit_code == 0, result.output
    assert "valide" in result.output


def test_validate_lists_violations_and_exits_with_1(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, pack)
    overlay = pack / "overlays" / "exemple-france" / "bu-services.yaml"
    overlay.write_text("products:\n  documents:\n    max_auto_amount: 8000\n", encoding="utf-8")

    result = runner.invoke(app, ["pack", "validate", str(pack)])

    assert result.exit_code == 1
    assert "overlays/exemple-france/bu-services.yaml" in result.output
    assert "products.documents.max_auto_amount" in result.output


def test_resolve_prints_values_with_their_origin() -> None:
    result = runner.invoke(
        app, ["pack", "resolve", str(DEMO_PACK), "--ou", "exemple-deutschland/bu-equipements"]
    )

    assert result.exit_code == 0, result.output
    line = next(
        text
        for text in result.output.splitlines()
        if text.startswith("products.documents.max_auto_amount")
    )
    assert "2000" in line
    assert "overlays/exemple-deutschland/_entite.yaml" in line


def test_resolve_unknown_org_unit_exits_with_2() -> None:
    result = runner.invoke(app, ["pack", "resolve", str(DEMO_PACK), "--ou", "exemple-italia"])

    assert result.exit_code == 2
    assert "exemple-italia" in result.output


def test_resolve_rejects_path_traversal() -> None:
    result = runner.invoke(app, ["pack", "resolve", str(DEMO_PACK), "--ou", "../../etc"])

    assert result.exit_code == 2


def test_missing_pack_exits_with_2(tmp_path: Path) -> None:
    result = runner.invoke(app, ["pack", "validate", str(tmp_path / "absent")])

    assert result.exit_code == 2
    assert "pack.yaml" in result.output


# Story S2 : schéma et secrets


def test_validate_reports_schema_errors_with_file_and_path(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, pack)
    overlay = pack / "overlays" / "exemple-france" / "bu-services.yaml"
    overlay.write_text("products:\n  documents:\n    max_auto_amout: 100\n", encoding="utf-8")

    result = runner.invoke(app, ["pack", "validate", str(pack)])

    assert result.exit_code == 1
    source = "overlays/exemple-france/bu-services.yaml"
    assert f"{source} : products.documents.max_auto_amout paramètre inconnu" in result.output


def test_resolve_shows_secret_references_as_written() -> None:
    result = runner.invoke(
        app, ["pack", "resolve", str(DEMO_PACK), "--ou", "exemple-france/bu-services"]
    )

    assert result.exit_code == 0, result.output
    assert "connectors.erp.endpoint = 'env://ODOO_FR_URL'" in result.output


@pytest.fixture
def demo_copy(tmp_path: Path) -> Path:
    """Copie du pack : résoudre des secrets écrit au journal d'audit du pack (S4)."""
    pack = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, pack, ignore=shutil.ignore_patterns(".intendant"))
    return pack


def test_resolve_with_secrets_masks_every_resolved_value(
    monkeypatch: pytest.MonkeyPatch, demo_copy: Path
) -> None:
    monkeypatch.setenv("ODOO_FR_URL", "https://odoo.exemple.fr")

    result = runner.invoke(
        app, ["pack", "resolve", str(demo_copy), "--ou", "exemple-france/bu-services", "--secrets"]
    )

    assert result.exit_code == 0, result.output
    assert "connectors.erp.endpoint = ***" in result.output
    assert "odoo.exemple.fr" not in result.output


def test_resolve_with_missing_secret_exits_with_2_naming_the_reference(
    monkeypatch: pytest.MonkeyPatch, demo_copy: Path
) -> None:
    monkeypatch.delenv("ODOO_FR_URL", raising=False)

    result = runner.invoke(
        app, ["pack", "resolve", str(demo_copy), "--ou", "exemple-france/bu-services", "--secrets"]
    )

    assert result.exit_code == 2
    assert "env://ODOO_FR_URL" in result.output


def test_resolve_with_secrets_on_an_invalid_pack_exits_with_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ODOO_FR_URL", "u")
    pack = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, pack)
    overlay = pack / "overlays" / "exemple-france" / "bu-services.yaml"
    overlay.write_text("budgets:\n  llm_monthly_eur: 5000\n", encoding="utf-8")

    result = runner.invoke(
        app, ["pack", "resolve", str(pack), "--ou", "exemple-france/bu-services", "--secrets"]
    )

    assert result.exit_code == 1
    assert "pack validate" in result.output

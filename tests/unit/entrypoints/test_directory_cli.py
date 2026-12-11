"""Commande `intendant directory` sur le pack et l'export SCIM de démonstration."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from intendant.bootstrap.cli import app

pytestmark = pytest.mark.unit

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"
runner = CliRunner()


@pytest.fixture
def pack(tmp_path: Path) -> Path:
    copy = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, copy, ignore=shutil.ignore_patterns(".intendant"))
    return copy


def _import(pack: Path) -> str:
    result = runner.invoke(
        app, ["directory", "import", str(pack), "--scim", str(pack / "annuaire-demo")]
    )
    assert result.exit_code == 0, result.output
    return result.output


def test_import_reports_counts_and_never_prints_personal_data(pack: Path) -> None:
    output = _import(pack)

    assert "6 UO, 3 utilisateurs" in output
    assert "1 inactif(s) et 1 sans groupe associé non importés" in output
    assert "exemple-industries.test" not in output
    assert ".intendant/annuaire.json" in output


def test_second_import_says_unchanged(pack: Path) -> None:
    _import(pack)

    assert "Annuaire inchangé" in _import(pack)


def test_inconsistent_export_exits_with_1_and_lists_problems(pack: Path) -> None:
    (pack / "annuaire-demo" / "Groups.json").write_text('{"Resources": []}', encoding="utf-8")

    result = runner.invoke(
        app, ["directory", "import", str(pack), "--scim", str(pack / "annuaire-demo")]
    )

    assert result.exit_code == 1
    assert "groupe associé absent de l'export : GRP-FR-SERVICES" in result.output


def test_user_shows_units_and_home(pack: Path) -> None:
    _import(pack)

    result = runner.invoke(
        app, ["directory", "user", str(pack), "alice.martin@exemple-industries.test"]
    )

    assert result.exit_code == 0, result.output
    assert "rattachement : exemple-france/bu-services/comptabilite" in result.output
    assert "- exemple-france/bu-services\n" in result.output


def test_unknown_user_exits_with_2(pack: Path) -> None:
    _import(pack)

    result = runner.invoke(
        app, ["directory", "user", str(pack), "david.roux@exemple-industries.test"]
    )

    assert result.exit_code == 2


def test_user_before_import_exits_with_2(pack: Path) -> None:
    result = runner.invoke(app, ["directory", "user", str(pack), "x@exemple.test"])

    assert result.exit_code == 2
    assert "intendant directory import" in result.output


def test_validate_says_when_unit_coherence_was_not_checked(pack: Path) -> None:
    result = runner.invoke(app, ["pack", "validate", str(pack)])

    assert result.exit_code == 0
    assert "annuaire non importé" in result.output


def test_validate_rejects_overlay_absent_from_imported_directory(pack: Path) -> None:
    _import(pack)
    (pack / "overlays" / "exemple-italia.yaml").write_text(
        "budgets:\n  llm_monthly_eur: 500\n", encoding="utf-8"
    )

    result = runner.invoke(app, ["pack", "validate", str(pack)])

    assert result.exit_code == 1
    assert "- overlays/exemple-italia.yaml : UO absente de l'annuaire" in result.output


def test_resolve_accepts_a_unit_known_only_from_the_directory(pack: Path) -> None:
    _import(pack)

    result = runner.invoke(
        app, ["pack", "resolve", str(pack), "--ou", "exemple-france/bu-services/comptabilite"]
    )

    assert result.exit_code == 0, result.output
    assert (
        "budgets.llm_monthly_eur = 200    ← overlays/exemple-france/bu-services.yaml"
        in result.output
    )

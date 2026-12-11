"""Commande `intendant audit verify` et audit des commandes du pack de démonstration."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from intendant.bootstrap.cli import app

pytestmark = pytest.mark.unit

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"
runner = CliRunner()
ENV = {"INTENDANT_ACTOR": "local:conformite"}


@pytest.fixture
def pack(tmp_path: Path) -> Path:
    copy = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, copy, ignore=shutil.ignore_patterns(".intendant"))
    return copy


def _import(pack: Path) -> None:
    result = runner.invoke(
        app, ["directory", "import", str(pack), "--scim", str(pack / "annuaire-demo")], env=ENV
    )
    assert result.exit_code == 0, result.output


def _verify(pack: Path, *options: str) -> tuple[int, str]:
    result = runner.invoke(app, ["audit", "verify", str(pack), *options])
    return result.exit_code, result.output


def test_empty_log_is_intact(pack: Path) -> None:
    assert _verify(pack) == (0, "Journal intègre : aucun événement\n")


def test_verify_prints_the_head_to_note(pack: Path) -> None:
    _import(pack)
    _import(pack)

    code, output = _verify(pack)

    head = json.loads((pack / ".intendant" / "audit.jsonl").read_text().splitlines()[-1])["hash"]
    assert code == 0
    assert "Journal intègre : 2 événement(s)" in output
    assert f"Tête : n°2 {head}" in output
    assert _verify(pack, "--ancre", head)[0] == 0


def test_tampered_log_exits_with_1_and_lists_problems(pack: Path) -> None:
    _import(pack)
    log = pack / ".intendant" / "audit.jsonl"
    log.write_text(log.read_text().replace('"accepte"', '"refuse"'), encoding="utf-8")

    code, output = _verify(pack)

    assert code == 1
    assert "Journal altéré : 1 problème(s)" in output
    assert "- événement n°1 : contenu modifié (hash invalide)" in output


def test_missing_noted_head_exits_with_1(pack: Path) -> None:
    code, output = _verify(pack, "--ancre", "a" * 64)

    assert code == 1
    assert "tête notée absente" in output


def test_invalid_actor_blocks_the_action_with_a_clear_message(pack: Path) -> None:
    result = runner.invoke(
        app,
        ["directory", "import", str(pack), "--scim", str(pack / "annuaire-demo")],
        env={"INTENDANT_ACTOR": "alice.martin@exemple-industries.test"},
    )

    assert result.exit_code == 2
    assert "événement d'audit refusé : actor" in result.output


def test_unwritable_audit_log_blocks_secret_resolution(pack: Path) -> None:
    (pack / ".intendant").mkdir()
    (pack / ".intendant" / "audit.jsonl").mkdir()

    result = runner.invoke(
        app,
        ["pack", "resolve", str(pack), "--ou", "exemple-france", "--secrets"],
        env={**ENV, "ODOO_FR_URL": "https://odoo.exemple.test"},
    )

    assert result.exit_code == 2
    assert "journal d'audit indisponible" in result.output
    assert "odoo.exemple.test" not in result.output

"""Commandes `intendant workflow`, sur une copie du pack de démonstration (base SQLite)."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from intendant.bootstrap.cli import app

pytestmark = pytest.mark.unit

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"
runner = CliRunner()
ENV = {
    "INTENDANT_ACTOR": "local:comptable",
    "OTEL_SDK_DISABLED": "true",
    "INTENDANT_DATABASE_URL": "",
}
RUN_ID = re.compile(r"approbation_depense-[0-9a-f]{32}")


@pytest.fixture
def pack(tmp_path: Path) -> Path:
    copy = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, copy, ignore=shutil.ignore_patterns(".intendant"))
    return copy


def _cli(*args: str) -> tuple[int, str, str]:
    result = runner.invoke(app, ["workflow", *args], env=ENV)
    return result.exit_code, result.stdout, result.stderr


def _start(pack: Path, org_unit: str, amount: str) -> tuple[int, str, str]:
    return _cli(
        "start",
        str(pack),
        "approbation_depense",
        "--uo",
        org_unit,
        "--entree",
        "reference=R-42",
        "--entree",
        f"montant={amount}",
    )


def test_start_under_the_ceiling_finishes(pack: Path) -> None:
    code, out, err = _start(pack, "exemple-france/bu-services", "3000")

    assert code == 0, err
    assert "terminé, décision approuve_auto" in out


def test_start_pauses_then_decide_resumes(pack: Path) -> None:
    code, out, _ = _start(pack, "exemple-deutschland/bu-equipements", "3000")
    assert code == 0
    assert "en attente à l'étape validation_humaine" in out
    match = RUN_ID.search(out)
    assert match is not None
    run_id = match.group(0)

    code, out, err = _cli(
        "decide", str(pack), run_id, "--uo", "exemple-deutschland", "--decision", "approuve"
    )

    assert code == 0, err
    assert "terminé, décision approuve" in out
    assert "terminé" in _cli("status", str(pack), run_id)[1]


def test_decision_from_another_unit_exits_with_1(pack: Path) -> None:
    _, out, _ = _start(pack, "exemple-deutschland/bu-equipements", "3000")
    match = RUN_ID.search(out)
    assert match is not None
    run_id = match.group(0)

    code, _, err = _cli(
        "decide", str(pack), run_id, "--uo", "exemple-france", "--decision", "rejete"
    )

    assert code == 1
    assert "Décision refusée" in err


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("status", "approbation_depense-absent"), "inconnu"),
        (("start", "inconnu", "--uo", "exemple-france"), "inconnu"),
    ],
)
def test_unknown_run_or_workflow_exits_with_2(
    pack: Path, args: tuple[str, ...], message: str
) -> None:
    code, _, err = _cli(args[0], str(pack), *args[1:])

    assert code == 2
    assert message in err


def test_invalid_input_exits_with_2(pack: Path) -> None:
    code, _, err = _start(pack, "exemple-france", "-5")

    assert code == 2
    assert "montant" in err


def test_unknown_unit_leaves_the_run_in_failure(pack: Path) -> None:
    code, _, err = _start(pack, "exemple-italia", "10")

    assert code == 2
    assert "exemple-italia" in err


def test_unreachable_database_exits_with_2_without_leaking_the_url(pack: Path) -> None:
    url = "postgresql://intendant:mot-de-passe-secret@127.0.0.1:9/intendant"
    result = runner.invoke(
        app, ["workflow", "status", str(pack), "x"], env={**ENV, "INTENDANT_DATABASE_URL": url}
    )

    assert result.exit_code == 2
    assert "mot-de-passe" not in result.output

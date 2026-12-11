"""Commandes `intendant llm complete` et `intendant llm spend`, simulées : aucun appel réel."""

from __future__ import annotations

import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from intendant.bootstrap.cli import app

pytestmark = pytest.mark.unit

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"
runner = CliRunner()
ENV = {
    "INTENDANT_ACTOR": "local:conformite",
    "INTENDANT_LLM_SIMULATION": "1",
    "OTEL_SDK_DISABLED": "true",
}


@pytest.fixture
def pack(tmp_path: Path) -> Path:
    copy = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, copy, ignore=shutil.ignore_patterns(".intendant"))
    return copy


def _complete(
    pack: Path, org_unit: str, *options: str, data: str = "Facture 118"
) -> tuple[int, str, str]:
    result = runner.invoke(
        app,
        [
            "llm",
            "complete",
            str(pack),
            "--uo",
            org_unit,
            "--produit",
            "documents",
            "--tache",
            "extraction",
            "--instructions",
            "Extrais le montant.",
            *options,
        ],
        input=data,
        env=ENV,
    )
    return result.exit_code, result.stdout, result.stderr


def test_simulated_call_prints_answer_model_and_cost(pack: Path) -> None:
    code, out, err = _complete(pack, "exemple-france/bu-services")

    assert code == 0, err
    assert "Réponse simulée" in out
    assert "Modèle : claude-sonnet-5-5" in err
    assert "coût :" in err


def test_sensitive_call_without_imposed_model_is_refused(pack: Path) -> None:
    code, _, err = _complete(pack, "exemple-france/bu-services", "--sensible")

    assert code == 1
    assert "Appel refusé" in err
    assert "llm.sensitive_tasks" in err


def test_sensitive_call_in_germany_goes_to_the_local_model(pack: Path) -> None:
    code, _, err = _complete(pack, "exemple-deutschland/bu-equipements", "--sensible")

    assert code == 0, err
    assert "Modèle : local/modele-heberge-en-allemagne" in err
    assert "coût : 0" in err


def test_unknown_unit_fails_without_any_call(pack: Path) -> None:
    code, _, err = _complete(pack, "exemple-italia")

    assert code == 2
    assert "exemple-italia" in err


def test_data_can_come_from_a_file(pack: Path, tmp_path: Path) -> None:
    file = tmp_path / "facture.txt"
    file.write_text("Facture 119", encoding="utf-8")

    code, _, err = _complete(pack, "exemple-france", "--donnees", str(file), data="")

    assert code == 0, err


def test_spend_lists_the_month_by_unit(pack: Path) -> None:
    _complete(pack, "exemple-france/bu-services")
    month = datetime.now(UTC).strftime("%Y-%m")

    result = runner.invoke(app, ["llm", "spend", str(pack), "--mois", month])

    assert result.exit_code == 0, result.output
    assert result.output.startswith("exemple-france/bu-services : 0.")


def test_spend_on_an_empty_month(pack: Path) -> None:
    result = runner.invoke(app, ["llm", "spend", str(pack), "--mois", "2020-01"])

    assert result.output == "Aucune dépense en 2020-01.\n"


def test_spend_rejects_an_invalid_month(pack: Path) -> None:
    result = runner.invoke(app, ["llm", "spend", str(pack), "--mois", "../x"])

    assert result.exit_code == 2
    assert "mois invalide" in result.stderr

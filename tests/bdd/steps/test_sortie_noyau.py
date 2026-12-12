import subprocess
import sys
from pathlib import Path

import pytest
from pytest_bdd import scenarios, then, when

pytestmark = pytest.mark.bdd
scenarios("sortie_noyau.feature")

ROOT = Path(__file__).resolve().parents[3]
UNIT = "exemple-france/bu-maintenance"
TWO_DAYS_SECONDS = 172_800


@when("je rejoue la recette chronométrée S27", target_fixture="preuve")
def recette() -> dict[str, str]:
    result = subprocess.run(
        [sys.executable, "scripts/verifier_nouvelle_bu.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    return dict(line.split("=", 1) for line in result.stdout.splitlines())


@then("le pack de Maintenance est valide en moins de deux jours")
def pack_valide(preuve: dict[str, str]) -> None:
    assert preuve["validation"] == "ok"
    assert 0 < float(preuve["secondes"]) < TWO_DAYS_SECONDS


@then("Maintenance applique son budget et hérite du connecteur et du seuil de validation")
def configuration(preuve: dict[str, str]) -> None:
    assert preuve["budget"] == f"120    ← overlays/{UNIT}.yaml"
    assert preuve["connecteur"] == "'odoo'    ← overlays/exemple-france/_entite.yaml"
    assert preuve["seuil_facture"] == "0.95    ← pack.yaml"


@then("le membre de Maintenance a accès à la BU et le membre allemand en reste isolé")
def annuaire(preuve: dict[str, str]) -> None:
    assert UNIT in preuve["unites_bruno"].split(",")
    assert preuve["unites_clara"].split(",") == ["exemple-deutschland/bu-equipements"]

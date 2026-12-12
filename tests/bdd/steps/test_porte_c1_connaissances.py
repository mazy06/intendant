"""Scénario de la porte qualité C1 sur le classement de référence."""

import json
from typing import Any

import pytest
from pytest_bdd import scenario, then, when
from scripts.evaluer_connaissances import REFERENCE, evaluate

pytestmark = pytest.mark.bdd


@scenario(
    "evaluation_connaissances.feature",
    "Les scores du corpus sont ventilés par langue et par unité",
)
def test_porte_de_qualite() -> None:
    pass


@when("je rejoue les classements du corpus de démonstration", target_fixture="rapport_c1")
def rejouer() -> dict[str, Any]:
    return evaluate(json.loads(REFERENCE.read_text(encoding="utf-8")))


@then("les réponses, les refus et les injections respectent les résultats attendus")
def qualite(rapport_c1: dict[str, Any]) -> None:
    global_scores = {
        row["mesure"]: (row["reussis"], row["total"])
        for row in rapport_c1["scores"]
        if row["groupe"] == "global"
    }
    assert global_scores == {
        "fidelite": (6, 6),
        "injection": (2, 2),
        "isolation": (11, 11),
        "refus": (3, 3),
    }
    assert rapport_c1["echecs"] == []


@then("le rapport vérifie l'isolation et ventile les scores")
def perimetres(rapport_c1: dict[str, Any]) -> None:
    groups = {row["groupe"] for row in rapport_c1["scores"] if row["mesure"] == "isolation"}
    assert {
        "langue:de",
        "langue:fr",
        "uo:exemple-deutschland/bu-equipements",
        "uo:exemple-france/bu-equipements",
    } <= groups

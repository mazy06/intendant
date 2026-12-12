import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from typer.testing import CliRunner

from intendant.bootstrap.cli import app

pytestmark = pytest.mark.bdd
scenarios("connecteur_connaissances.feature")

PACK = Path(__file__).resolve().parents[3] / "packs/exemple-groupe"
FR = ["GRP-FR-EQUIPEMENTS"]
DE = ["GRP-DE-EQUIPEMENTS"]
GLOBAL = ["GRP-TOUS-SALARIES"]


class Monde:
    def __init__(self, path: Path) -> None:
        self.pack = path / "pack"
        shutil.copytree(PACK, self.pack, ignore=shutil.ignore_patterns(".intendant", "depot"))
        self.files = path / "connaissances"
        self.files.mkdir()
        self.index: dict[str, dict[str, Any]] = {}
        self.catalogue = self.pack / ".intendant/connaissances.sqlite"

    def ajoute(self, key: str, language: str, unit: str | None, groups: list[str]) -> None:
        file = f"{key}.md"
        (self.files / file).write_text(f"# {key}\n\nUne source fictive.\n")
        self.index[key] = {
            "id": key,
            "fichier": f"connaissances/{file}",
            "langue": language,
            "uo": unit,
            "groupes_lecteurs": groups,
            "titre": key,
        }

    def commande(self, command: str, *args: str) -> tuple[int, dict[str, Any]]:
        (self.files / "index.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in self.index.values())
        )
        result = CliRunner().invoke(
            app,
            [
                "connaissances",
                command,
                str(self.pack),
                "--dossier",
                str(self.files),
                "--scim",
                str(self.pack / "annuaire-demo"),
                *args,
            ],
            env={"OTEL_SDK_DISABLED": "true", "INTENDANT_ACTOR": "local:tester"},
        )
        if result.exception and not isinstance(result.exception, SystemExit):
            raise result.exception
        assert result.exit_code in (0, 1, 2), result.output
        return result.exit_code, json.loads(result.stdout)

    def en_catalogue(self) -> set[str]:
        with closing(sqlite3.connect(self.catalogue)) as db:
            return {row[0] for row in db.execute("SELECT id FROM documents")}


@given("un dossier FR et DE avec les groupes de l'annuaire", target_fixture="monde")
def initialise(tmp_path: Path) -> Monde:
    monde = Monde(tmp_path)
    monde.ajoute("fr", "fr", "exemple-france/bu-equipements", FR)
    monde.ajoute("de", "de", "exemple-deutschland/bu-equipements", DE)
    return monde


@given("une pièce française partagée avec l'ensemble du personnel")
def partage(monde: Monde) -> None:
    monde.ajoute("trop-large", "fr", "exemple-france/bu-equipements", FR + GLOBAL)


@given("une mise à jour de la source et de l'annuaire")
def changement(monde: Monde) -> None:
    (monde.files / "fr.md").write_text("Mise à jour de la consigne\n")
    monde.ajoute("nouvelle", "fr", None, GLOBAL)
    del monde.index["de"]
    (monde.files / "de.md").unlink()
    groupe = monde.pack / "annuaire-demo/Groups.json"
    data = json.loads(groupe.read_text())
    next(row for row in data["Resources"] if row["displayName"] == FR[0])["members"] = []
    groupe.write_text(json.dumps(data))


@given("les droits d'une pièce admise débordent de son unité")
def nouveaux_droits(monde: Monde) -> None:
    monde.index["fr"]["groupes_lecteurs"] = FR + GLOBAL


@when("j'audite le dossier", target_fixture="rapport")
def audite(monde: Monde) -> tuple[int, dict[str, Any]]:
    return monde.commande("auditer")


@when(parsers.parse('je synchronise en mode "{mode}"'), target_fixture="rapport")
def synchro(monde: Monde, mode: str) -> tuple[int, dict[str, Any]]:
    return monde.commande("synchroniser", "--mode", mode)


@then("le document trop partagé est signalé sans créer de catalogue")
def signale(monde: Monde, rapport: tuple[int, dict[str, Any]]) -> None:
    code, data = rapport
    assert code == 1
    assert data["anomalies"] == [
        {"document": "trop-large", "motif": "partage_hors_unite", "groupe": GLOBAL[0]}
    ]
    assert not monde.catalogue.exists()


@then("la synchronisation est bloquée")
def bloque(monde: Monde, rapport: tuple[int, dict[str, Any]]) -> None:
    assert rapport[0] == 1
    assert rapport[1]["statut"] == "bloque"
    assert not monde.en_catalogue()


@then("seules les deux pièces conformes sont admises")
def conforme(monde: Monde, rapport: tuple[int, dict[str, Any]]) -> None:
    assert rapport[0] == 0
    assert monde.en_catalogue() == {"fr", "de"}


@then("la mise à jour distingue les quatre types de changement")
def mise_a_jour(monde: Monde, rapport: tuple[int, dict[str, Any]]) -> None:
    code, data = rapport
    assert code == 0
    assert data["ajouts"] == ["nouvelle"]
    assert data["modifications"] == ["fr"]
    assert data["suppressions"] == ["de"]
    assert data["droits_modifies"] == ["fr"]
    assert monde.en_catalogue() == {"fr", "nouvelle"}


@then("le rejeu ne signale aucun changement")
def rejeu(rapport: tuple[int, dict[str, Any]]) -> None:
    code, data = rapport
    assert code == 0
    assert all(
        not data[key] for key in ("ajouts", "modifications", "suppressions", "droits_modifies")
    )


@then("la pièce trop partagée est retirée du catalogue")
def retire(monde: Monde, rapport: tuple[int, dict[str, Any]]) -> None:
    assert rapport[1]["suppressions"] == ["fr"]
    assert monde.en_catalogue() == {"de"}


@given("un export d'annuaire illisible")
def annuaire_invalide(monde: Monde) -> None:
    (monde.pack / "annuaire-demo/Groups.json").write_text("?")


@then("la source invalide suspend les admissions précédentes")
def suspend(monde: Monde, rapport: tuple[int, dict[str, Any]]) -> None:
    assert rapport[0] == 2
    assert rapport[1]["suppressions"] == ["de", "fr"]
    assert not monde.en_catalogue()

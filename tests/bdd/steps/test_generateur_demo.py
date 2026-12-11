"""Étapes des scénarios « Générateur déterministe du groupe fictif » (S9)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from typer.testing import CliRunner, Result

from intendant.bootstrap.cli import app
from intendant.bootstrap.services import build_pack_services, build_scim_source

pytestmark = pytest.mark.bdd

PACKS = Path(__file__).resolve().parents[3] / "packs"

scenarios("generateur_demo.feature")


class Monde:
    def __init__(self, racine: Path) -> None:
        self.racine = racine
        self.sorties: list[Path] = []
        self.resultat: Result | None = None
        self.droits: dict[str, list[str]] = {}

    @property
    def sortie(self) -> Path:
        return self.sorties[0] if self.sorties else self.racine / "sortie-1"

    def generer(self, profil: str, graine: int, sortie: Path | None = None) -> None:
        sortie = sortie or self.racine / f"sortie-{len(self.sorties) + 1}"
        arguments = ["--seed", str(graine), "--profile", profil, "--out", str(sortie)]
        self.resultat = CliRunner().invoke(app, ["demo", "generate", *arguments])
        self.sorties.append(sortie)

    def json(self, relatif: str) -> Any:
        return json.loads((self.sortie / relatif).read_text(encoding="utf-8"))


def _fichiers(dossier: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(dossier)): p.read_bytes()
        for p in sorted(dossier.rglob("*"))
        if p.is_file()
    }


@pytest.fixture
def monde(tmp_path: Path) -> Monde:
    return Monde(tmp_path)


@given(parsers.parse('un dossier de sortie contenant "{nom}"'))
def dossier_occupe(monde: Monde, nom: str) -> None:
    monde.sortie.mkdir(parents=True)
    (monde.sortie / nom).write_text("à garder", encoding="utf-8")


@when(parsers.parse('on génère le profil "{profil}" avec la graine {graine:d}'))
def generer(monde: Monde, profil: str, graine: int) -> None:
    if monde.sortie.exists() and not monde.sorties:
        # Dossier préparé par un « Étant donné » : on vise celui-là.
        monde.generer(profil, graine, monde.sortie)
        return
    monde.generer(profil, graine)


@when(parsers.parse('on génère à nouveau le profil "{profil}" avec la graine {graine:d}'))
def regenerer(monde: Monde, profil: str, graine: int) -> None:
    monde.generer(profil, graine)


@when(parsers.parse('on importe l\'annuaire généré dans le pack "{pack}"'))
def importer(monde: Monde, pack: str) -> None:
    dossier = monde.racine / pack
    shutil.copytree(PACKS / pack, dossier, ignore=shutil.ignore_patterns(".intendant"))
    env = {"OTEL_SDK_DISABLED": "true", "INTENDANT_ACTOR": "local:test"}
    services = build_pack_services(dossier, env)
    services.import_directory.execute(build_scim_source(monde.sortie / "annuaire"))
    annuaire = services.read.directory.load()
    assert annuaire is not None
    utilisateurs = monde.json("annuaire/Users.json")["Resources"]
    monde.droits = {
        u["userName"]: [p.value for p in annuaire.readable_by(u["userName"])] for u in utilisateurs
    }


@then("la génération réussit")
def reussit(monde: Monde) -> None:
    assert monde.resultat is not None
    assert monde.resultat.exit_code == 0, monde.resultat.output


@then(parsers.parse("la génération est refusée avec le code {code:d}"))
def refusee(monde: Monde, code: int) -> None:
    assert monde.resultat is not None
    assert monde.resultat.exit_code == code, monde.resultat.output


@then(parsers.parse("l'annuaire compte {nombre:d} salariés"))
def salaries(monde: Monde, nombre: int) -> None:
    users = monde.json("annuaire/Users.json")
    assert users["totalResults"] == nombre == len(users["Resources"])


@then("les référentiels contiennent des fournisseurs français et allemands")
def fournisseurs(monde: Monde) -> None:
    pays = {f["pays"] for f in monde.json("referentiels/fournisseurs.json")["fournisseurs"]}
    assert pays == {"FR", "DE"}


@then("toutes les données sont marquées fictives")
def fictives(monde: Monde) -> None:
    assert monde.json("MANIFEST.json")["fictif"] is True
    for nom in ("fournisseurs", "clients"):
        assert all(f["fictif"] for f in monde.json(f"referentiels/{nom}.json")[nom])
    users = monde.json("annuaire/Users.json")["Resources"]
    assert all(u["userName"].endswith(".test") for u in users)


@then("les deux générations sont identiques octet pour octet")
def identiques(monde: Monde) -> None:
    premiere, seconde = (_fichiers(s) for s in monde.sorties)
    assert premiere
    assert premiere == seconde


@then("les deux générations diffèrent")
def differentes(monde: Monde) -> None:
    premiere, seconde = (_fichiers(s) for s in monde.sorties)
    assert premiere["annuaire/Users.json"] != seconde["annuaire/Users.json"]


@then(parsers.parse('l\'annuaire contient "{nom}" dans les groupes "{groupes}"'))
def dans_les_groupes(monde: Monde, nom: str, groupes: str) -> None:
    users = {u["id"]: u["userName"] for u in monde.json("annuaire/Users.json")["Resources"]}
    membre_de = {
        g["displayName"]
        for g in monde.json("annuaire/Groups.json")["Resources"]
        if nom in {users[m["value"]] for m in g["members"]}
    }
    assert {g.strip() for g in groupes.split(",")} <= membre_de


@then(parsers.parse('l\'annuaire contient "{nom}" inactif'))
def inactif(monde: Monde, nom: str) -> None:
    users = {u["userName"]: u for u in monde.json("annuaire/Users.json")["Resources"]}
    assert users[nom]["active"] is False


@then("les droits de chaque salarié sont ceux de la vérité terrain")
def droits(monde: Monde) -> None:
    lignes = (monde.sortie / "verite-terrain" / "droits-attendus.jsonl").read_text(encoding="utf-8")
    attendus = {d["utilisateur"]: d["uo"] for d in map(json.loads, lignes.splitlines())}
    assert attendus.keys() == monde.droits.keys()
    ecarts = {u: (monde.droits[u], attendus[u]) for u in attendus if monde.droits[u] != attendus[u]}
    assert not ecarts, list(ecarts.items())[:3]
    assert any(attendus.values()), "vérité terrain vide"


@then("aucun fichier n'est écrit")
def rien(monde: Monde) -> None:
    assert not monde.sortie.exists() or not any(monde.sortie.iterdir())


@then(parsers.parse('le dossier ne contient que "{nom}"'))
def seulement(monde: Monde, nom: str) -> None:
    assert [p.name for p in monde.sortie.iterdir()] == [nom]

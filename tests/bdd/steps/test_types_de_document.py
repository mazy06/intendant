"""Étapes des scénarios « Types de document déclarés dans le pack » (story S13)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml
from pytest_bdd import given, parsers, scenarios, then, when
from typer.testing import CliRunner

from intendant.bootstrap.cli import app
from intendant.bootstrap.services import build_document_catalog, build_pack_services
from intendant.documents.public import CatalogView
from intendant.organisation.public import ConfigViolation

pytestmark = pytest.mark.bdd

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"

scenarios("types_de_document.feature")


class Monde:
    def __init__(self) -> None:
        self.pack_dir = Path()
        self.view: CatalogView | None = None
        self.violations: tuple[ConfigViolation, ...] = ()
        self.document: dict[str, Any] = {}
        self.exit_code = -1
        self.output = ""


@pytest.fixture
def monde() -> Monde:
    return Monde()


def _edit(file: Path, path: str, value: object) -> None:
    document = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
    *parents, leaf = path.split(".")
    node = document
    for key in parents:
        node = node.setdefault(key, {})
    node[leaf] = value
    file.write_text(yaml.safe_dump(document, allow_unicode=True), encoding="utf-8")


@given("le pack du groupe Exemple Industries")
def pack_du_groupe(monde: Monde, tmp_path: Path) -> None:
    monde.pack_dir = tmp_path / "exemple-groupe"
    shutil.copytree(DEMO_PACK, monde.pack_dir)


@given(parsers.parse('la surcharge "{org_unit}" fixe "{path}" à {valeur}'))
def surcharge_fixe(monde: Monde, org_unit: str, path: str, valeur: str) -> None:
    _edit(monde.pack_dir / "overlays" / f"{org_unit}.yaml", path, json.loads(valeur))


@given(
    parsers.parse(
        'la surcharge "{org_unit}" déclare le type "{name}" validé sans humain jusqu\'à {montant:d}'
    )
)
def nouveau_type(monde: Monde, org_unit: str, name: str, montant: int) -> None:
    declared = {
        "label": "Type ajouté par la BU",
        "fields": {"type": "object", "required": ["numero"]},
        "controls": ["date_valide"],
        "human_review_always": ["changement_iban"],
        "auto_validate_threshold": 0.99,
        "max_auto_amount": montant,
        "action": "export_csv",
        "approval": [{"roles": ["manager_bu"]}],
    }
    path = f"products.documents.types.{name}"
    _edit(monde.pack_dir / "overlays" / f"{org_unit}.yaml", path, declared)


@given(parsers.parse('le groupe fixe "{path}" à {valeur}'))
def groupe_fixe(monde: Monde, path: str, valeur: str) -> None:
    _edit(monde.pack_dir / "pack.yaml", f"defaults.{path}", json.loads(valeur))


@given(parsers.parse("une note de frais de {montant} EUR pour un repas"))
def note_de_frais(monde: Monde, montant: str) -> None:
    monde.document = {
        "salarie": "Salarié fictif",
        "date": "2026-11-20",
        "montant_ttc": montant,
        "devise": "EUR",
        "motif": "repas",
    }


@given("une note de frais sans montant")
def note_sans_montant(monde: Monde) -> None:
    note_de_frais(monde, "0")
    del monde.document["montant_ttc"]


@when(parsers.parse('on consulte les types de document de "{org_unit}"'))
def consulte(monde: Monde, org_unit: str) -> None:
    monde.view = build_document_catalog(monde.pack_dir, environ={}).types_for(org_unit)


@when(parsers.parse('on vérifie le document comme "{type_name}" pour "{org_unit}"'))
def verifie(monde: Monde, type_name: str, org_unit: str, tmp_path: Path) -> None:
    document = tmp_path / "document.json"
    document.write_text(json.dumps(monde.document), encoding="utf-8")
    args = ["documents", "check", str(monde.pack_dir), str(document), "--type", type_name]
    result = CliRunner().invoke(app, [*args, "--ou", org_unit], env={})
    monde.exit_code, monde.output = result.exit_code, result.output


@when("on valide le pack")
def valide(monde: Monde) -> None:
    monde.violations = build_pack_services(monde.pack_dir, environ={}).validate.execute()


def _type(monde: Monde, name: str) -> Any:
    assert monde.view is not None
    return next(t for t in monde.view.types if t.name == name)


@then(parsers.parse('les types de document sont "{noms}"'))
def types_sont(monde: Monde, noms: str) -> None:
    assert monde.view is not None
    assert ", ".join(t.name for t in monde.view.types) == noms


@then(parsers.parse('le type "{name}" ne valide sans humain que jusqu\'à {montant:d}'))
def plafond(monde: Monde, name: str, montant: int) -> None:
    assert _type(monde, name).max_auto_amount == montant


@then(parsers.parse('l\'origine de "{type_name}.{parameter}" est "{source}"'))
def origine(monde: Monde, type_name: str, parameter: str, source: str) -> None:
    assert monde.view is not None
    assert monde.view.origin(type_name, parameter) == source


@then(parsers.parse('le type "{name}" est validé par "{roles}" pour {montant}'))
def circuit(monde: Monde, name: str, roles: str, montant: str) -> None:
    assert ", ".join(_type(monde, name).approvers_for(float(montant))) == roles


@then("le document est conforme")
def conforme(monde: Monde) -> None:
    assert monde.exit_code == 0, monde.output
    assert "Document conforme au type" in monde.output


@then(parsers.parse('le document est refusé pour "{probleme}"'))
def refuse(monde: Monde, probleme: str) -> None:
    assert monde.exit_code == 1
    assert f"- {probleme}" in monde.output


@then("le pack est invalide")
def invalide(monde: Monde) -> None:
    assert monde.violations


@then(parsers.parse('la violation vise "{source}" et "{path}" pour "{raison}"'))
def violation(monde: Monde, source: str, path: str, raison: str) -> None:
    found = [(v.source, v.path, v.reason) for v in monde.violations]
    assert any(s == source and p == path and raison in r for s, p, r in found), found

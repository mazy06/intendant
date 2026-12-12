"""Étapes des scénarios « Configuration effective d'une UO » (story S1)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml
from pytest_bdd import given, parsers, scenarios, then, when

from intendant.bootstrap.services import build_pack_services
from intendant.organisation.public import (
    ConfigViolation,
    EffectiveConfiguration,
    OrgUnitPath,
)

pytestmark = pytest.mark.bdd

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"

scenarios("configuration_effective.feature")


class Monde:
    """État partagé entre les étapes d'un scénario."""

    def __init__(self) -> None:
        self.pack_dir = Path()
        self.configuration: EffectiveConfiguration | None = None
        self.violations: tuple[ConfigViolation, ...] = ()
        self.parametre = ""


@pytest.fixture
def monde() -> Monde:
    return Monde()


def _overlay_file(pack_dir: Path, org_unit: str) -> Path:
    return pack_dir / "overlays" / f"{org_unit}.yaml"


def _set_path(document: dict[str, object], path: str, value: object) -> None:
    *parents, leaf = path.split(".")
    node = document
    for key in parents:
        node = node.setdefault(key, {})  # type: ignore[assignment]
    node[leaf] = value


def _edit_overlay(monde: Monde, org_unit: str, path: str, value: object) -> None:
    overlay = _overlay_file(monde.pack_dir, org_unit)
    document = yaml.safe_load(overlay.read_text(encoding="utf-8")) or {}
    _set_path(document, path, value)
    overlay.write_text(yaml.safe_dump(document, allow_unicode=True), encoding="utf-8")


@given("le pack du groupe Exemple Industries")
def pack_du_groupe(monde: Monde, tmp_path: Path) -> None:
    monde.pack_dir = tmp_path / "exemple-groupe"
    shutil.copytree(DEMO_PACK, monde.pack_dir)


@given(parsers.parse('la surcharge "{org_unit}" fixe "{path}" à {montant:d}'))
def surcharge_fixe(monde: Monde, org_unit: str, path: str, montant: int) -> None:
    _edit_overlay(monde, org_unit, path, montant)


@given(parsers.parse('la surcharge "{org_unit}" remplace "{path}" par "{valeur}"'))
def surcharge_remplace(monde: Monde, org_unit: str, path: str, valeur: str) -> None:
    _edit_overlay(monde, org_unit, path, {"$replace": [valeur]})


@when(parsers.parse('on calcule la configuration effective de "{org_unit}"'))
def calcule(monde: Monde, org_unit: str) -> None:
    services = build_pack_services(monde.pack_dir)
    monde.configuration = services.resolve.execute(OrgUnitPath(org_unit)).configuration


@when("on valide le pack")
def valide(monde: Monde) -> None:
    monde.violations = build_pack_services(monde.pack_dir).validate.execute()


@then(parsers.parse('le paramètre "{path}" vaut "{attendu}"'))
def parametre_vaut(monde: Monde, path: str, attendu: str) -> None:
    assert monde.configuration is not None
    monde.parametre = path
    assert str(monde.configuration.value(path)) == attendu


@then(parsers.parse('son origine est "{source}"'))
def origine(monde: Monde, source: str) -> None:
    assert monde.configuration is not None
    assert monde.configuration.origin(monde.parametre) == source


@then("le pack est invalide")
def pack_invalide(monde: Monde) -> None:
    assert monde.violations


@then("le pack est valide")
def pack_valide(monde: Monde) -> None:
    assert monde.violations == ()


@then(parsers.parse('une erreur nomme "{source}" et "{path}"'))
def erreur_nomme(monde: Monde, source: str, path: str) -> None:
    assert any(v.source == source and v.path == path for v in monde.violations)


@given(parsers.parse('le groupe déclare la politique ERP "{mode}" avec le rôle "{role}"'))
def politique_erp(monde: Monde, mode: str, role: str) -> None:
    file = monde.pack_dir / "pack.yaml"
    pack = yaml.safe_load(file.read_text(encoding="utf-8"))
    settings = pack["defaults"]["products"]["documents"]
    settings.update(mcp_draft_mode=mode, mcp_draft_role=role)
    file.write_text(yaml.safe_dump(pack, allow_unicode=True), encoding="utf-8")


@given(parsers.parse('la surcharge "{org_unit}" fixe "{path}" à la valeur "{valeur}"'))
def surcharge_texte(monde: Monde, org_unit: str, path: str, valeur: str) -> None:
    _edit_overlay(monde, org_unit, path, valeur)

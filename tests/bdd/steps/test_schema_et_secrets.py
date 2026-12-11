"""Étapes des scénarios « Validation du pack par son schéma et références de secrets » (S2)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml
from pytest_bdd import given, parsers, scenarios, then, when

from intendant.bootstrap.services import build_pack_services
from intendant.organisation.public import (
    ConfigViolation,
    MissingSecretsError,
    OrgUnitPath,
    RuntimeConfiguration,
)

pytestmark = pytest.mark.bdd

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"

scenarios("schema_et_secrets.feature")


class Monde:
    """État partagé entre les étapes d'un scénario."""

    def __init__(self) -> None:
        self.pack_dir = Path()
        self.environ: dict[str, str] = {}
        self.violations: tuple[ConfigViolation, ...] = ()
        self.runtime: RuntimeConfiguration | None = None
        self.erreur: MissingSecretsError | None = None
        self.parametre = ""


@pytest.fixture
def monde() -> Monde:
    return Monde()


def _edit(pack_dir: Path, relative: str, path: str, value: object) -> None:
    file = pack_dir / relative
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


@given(parsers.parse('la surcharge "{org_unit}" fixe "{path}" au texte "{texte}"'))
def surcharge_texte(monde: Monde, org_unit: str, path: str, texte: str) -> None:
    _edit(monde.pack_dir, f"overlays/{org_unit}.yaml", path, texte)


@given(parsers.parse('la surcharge "{org_unit}" fixe "{path}" à {nombre:d}'))
def surcharge_nombre(monde: Monde, org_unit: str, path: str, nombre: int) -> None:
    _edit(monde.pack_dir, f"overlays/{org_unit}.yaml", path, nombre)


@given(parsers.parse("le pack déclare la version de schéma {version:d}"))
def version_schema(monde: Monde, version: int) -> None:
    _edit(monde.pack_dir, "pack.yaml", "schema_version", version)


@given(parsers.parse('la variable d\'environnement "{nom}" vaut "{valeur}"'))
def variable(monde: Monde, nom: str, valeur: str) -> None:
    monde.environ[nom] = valeur


@when("on valide le pack")
def valide(monde: Monde) -> None:
    monde.violations = build_pack_services(monde.pack_dir, environ={}).validate.execute()


@when(parsers.parse('on résout les secrets de "{org_unit}"'))
def resout(monde: Monde, org_unit: str) -> None:
    services = build_pack_services(monde.pack_dir, environ=monde.environ)
    try:
        monde.runtime = services.runtime.execute(OrgUnitPath(org_unit))
    except MissingSecretsError as error:
        monde.erreur = error


@then("le pack est invalide")
def pack_invalide(monde: Monde) -> None:
    assert monde.violations


@then(parsers.parse('une erreur nomme "{source}" et "{path}"'))
def erreur_nomme(monde: Monde, source: str, path: str) -> None:
    assert any(v.source == source and v.path == path for v in monde.violations), monde.violations


@then(parsers.parse('le paramètre "{path}" s\'affiche "{affiche}"'))
def affiche(monde: Monde, path: str, affiche: str) -> None:
    assert monde.runtime is not None
    monde.parametre = path
    assert str(monde.runtime.value(path)) == affiche
    assert repr(monde.runtime.value(path)) == affiche


@then(parsers.parse('sa valeur révélée est "{valeur}"'))
def revelee(monde: Monde, valeur: str) -> None:
    assert monde.runtime is not None
    assert monde.runtime.reveal(monde.parametre) == valeur


@then(parsers.parse('la résolution échoue en citant "{reference}"'))
def echec(monde: Monde, reference: str) -> None:
    assert monde.erreur is not None
    assert reference in str(monde.erreur)

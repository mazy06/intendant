"""Étapes des scénarios « Import de l'organisation depuis l'annuaire SCIM » (S3)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml
from pytest_bdd import given, parsers, scenarios, then, when

from intendant.bootstrap.services import build_pack_services, build_scim_source
from intendant.organisation.public import (
    ConfigViolation,
    DirectoryImportError,
    ImportReport,
    OrgUnitPath,
    PackServices,
    Resolution,
)

pytestmark = pytest.mark.bdd

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"
SNAPSHOT = Path(".intendant") / "annuaire.json"

scenarios("annuaire_scim.feature")


class Monde:
    """État partagé entre les étapes d'un scénario."""

    def __init__(self) -> None:
        self.pack_dir = Path()
        self.reports: list[ImportReport] = []
        self.snapshot = b""
        self.erreur: DirectoryImportError | None = None
        self.violations: tuple[ConfigViolation, ...] = ()
        self.resolution: Resolution | None = None

    def services(self) -> PackServices:
        return build_pack_services(self.pack_dir, environ={})

    def importer(self) -> None:
        source = build_scim_source(self.pack_dir / "annuaire-demo")
        try:
            self.reports.append(self.services().import_directory.execute(source))
        except DirectoryImportError as error:
            self.erreur = error


@pytest.fixture
def monde() -> Monde:
    return Monde()


@given("le pack du groupe Exemple Industries et son export SCIM de démonstration")
def pack_et_export(monde: Monde, tmp_path: Path) -> None:
    monde.pack_dir = tmp_path / "exemple-groupe"
    shutil.copytree(DEMO_PACK, monde.pack_dir)


@given(parsers.parse('une surcharge "{org_unit}" qui fixe "{path}" à {nombre:d}'))
def surcharge_hors_annuaire(monde: Monde, org_unit: str, path: str, nombre: int) -> None:
    section, key = path.split(".")
    file = monde.pack_dir / "overlays" / f"{org_unit}.yaml"
    file.write_text(yaml.safe_dump({section: {key: nombre}}), encoding="utf-8")


@when("on importe l'annuaire")
def importer(monde: Monde) -> None:
    monde.importer()
    assert monde.erreur is None, monde.erreur
    monde.snapshot = (monde.pack_dir / SNAPSHOT).read_bytes()


@when("on importe de nouveau le même annuaire")
def reimporter(monde: Monde) -> None:
    monde.importer()


@when(parsers.parse('le mapping associe le groupe "{group}" à l\'UO "{org_unit}"'))
def mapping_supplementaire(monde: Monde, group: str, org_unit: str) -> None:
    file = monde.pack_dir / "directory.yaml"
    document = yaml.safe_load(file.read_text(encoding="utf-8"))
    document["mappings"].append({"group": group, "org_unit": org_unit})
    file.write_text(yaml.safe_dump(document), encoding="utf-8")


@when(parsers.parse('on résout la configuration de "{org_unit}"'))
def resoudre(monde: Monde, org_unit: str) -> None:
    monde.resolution = monde.services().resolve.execute(OrgUnitPath(org_unit))


@when("on valide le pack")
def valider(monde: Monde) -> None:
    monde.violations = monde.services().validate.execute()


@then(parsers.parse("l'annuaire compte {units:d} UO et {users:d} utilisateurs"))
def compte(monde: Monde, units: int, users: int) -> None:
    report = monde.reports[-1]
    assert (report.org_units, report.users) == (units, users)


@then(
    parsers.parse(
        "le rapport signale {inactive:d} utilisateur inactif "
        "et {unattached:d} utilisateur sans groupe associé"
    )
)
def rapport(monde: Monde, inactive: int, unattached: int) -> None:
    report = monde.reports[-1]
    assert (report.inactive, report.unattached) == (inactive, unattached)


@then(parsers.parse('"{user_name}" appartient à {count:d} UO et est rattachée à "{home}"'))
def rattachement(monde: Monde, user_name: str, count: int, home: str) -> None:
    member = monde.services().directory.member(user_name)
    assert len(member.org_units) == count
    assert member.home == OrgUnitPath(home)


@then(parsers.parse('"{path}" vaut {value:d} et vient de "{source}"'))
def valeur_heritee(monde: Monde, path: str, value: int, source: str) -> None:
    assert monde.resolution is not None
    configuration = monde.resolution.configuration
    assert configuration.values[path] == value
    assert configuration.origin(path) == source


@then("le pack est invalide")
def invalide(monde: Monde) -> None:
    assert monde.violations


@then(parsers.parse('une erreur nomme "{source}" et "{reason}"'))
def erreur_nommee(monde: Monde, source: str, reason: str) -> None:
    assert any(v.source == source and reason in v.reason for v in monde.violations), (
        monde.violations
    )


@then("le second import indique que l'annuaire est inchangé")
def inchange(monde: Monde) -> None:
    assert [r.changed for r in monde.reports] == [True, False]


@then("l'instantané est identique octet pour octet")
def instantane_identique(monde: Monde) -> None:
    assert (monde.pack_dir / SNAPSHOT).read_bytes() == monde.snapshot


@then(parsers.parse('l\'import échoue en citant "{text}"'))
def echec(monde: Monde, text: str) -> None:
    assert monde.erreur is not None
    assert text in str(monde.erreur)

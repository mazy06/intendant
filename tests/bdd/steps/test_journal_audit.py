"""Étapes des scénarios « Journal d'audit chaîné et traces des traitements » (S4)."""

from __future__ import annotations

import contextlib
import itertools
import json
import logging
import shutil
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pytest_bdd import given, parsers, scenarios, then, when

from intendant.bootstrap.services import AUDIT_LOG, build_audit_verifier, build_pack_services
from intendant.organisation.infrastructure.directory import ScimExportReader
from intendant.organisation.public import (
    DirectoryImportError,
    OrgUnitPath,
    PackServices,
    UnknownMemberError,
)
from intendant.socle.audit.domain.journal import next_event
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog
from intendant.socle.audit.public import AuditEntry, AuditEvent, ChainReport

pytestmark = pytest.mark.bdd

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"
SECRET_VALUE = "https://odoo-fr.exemple.test/?jeton=valeur-secrete-42"  # noqa: S105 (secret fictif)

scenarios("journal_audit.feature")


class Monde:
    def __init__(self, exporter: InMemorySpanExporter) -> None:
        self.pack_dir = Path()
        self.env: dict[str, str] = {"ODOO_FR_URL": SECRET_VALUE}
        self.exporter = exporter
        self.provider = TracerProvider()
        self.provider.add_span_processor(SimpleSpanProcessor(exporter))
        self.anchor: str | None = None
        self.report: ChainReport | None = None

    def services(self) -> PackServices:
        return build_pack_services(self.pack_dir, self.env, self.provider)

    @property
    def log_path(self) -> Path:
        return self.pack_dir / AUDIT_LOG

    def events(self) -> list[AuditEvent]:
        records = list(JsonlAuditLog(self.log_path).records())
        assert all(isinstance(r, AuditEvent) for r in records), records
        return [r for r in records if isinstance(r, AuditEvent)]

    def lines(self) -> list[str]:
        return self.log_path.read_text(encoding="utf-8").splitlines(keepends=True)

    def write_lines(self, lines: list[str]) -> None:
        self.log_path.write_text("".join(lines), encoding="utf-8")

    def spans(self) -> tuple[ReadableSpan, ...]:
        return self.exporter.get_finished_spans()


@pytest.fixture
def monde() -> Iterator[Monde]:
    exporter = InMemorySpanExporter()
    world = Monde(exporter)
    yield world
    world.provider.shutdown()


@given("le pack du groupe Exemple Industries et son export SCIM de démonstration")
def pack_et_export(monde: Monde, tmp_path: Path) -> None:
    monde.pack_dir = tmp_path / "exemple-groupe"
    shutil.copytree(DEMO_PACK, monde.pack_dir, ignore=shutil.ignore_patterns(".intendant"))


@given(parsers.parse('l\'acteur "{actor}"'))
def acteur(monde: Monde, actor: str) -> None:
    monde.env["INTENDANT_ACTOR"] = actor


@given("un export SCIM dont un groupe cite un membre inconnu")
def export_incoherent(monde: Monde) -> None:
    file = monde.pack_dir / "annuaire-demo" / "Groups.json"
    document = json.loads(file.read_text(encoding="utf-8"))
    document["Resources"][0]["members"].append({"value": "u-999", "type": "User"})
    file.write_text(json.dumps(document), encoding="utf-8")


@given(parsers.parse("un journal de {count:d} événements"))
def journal(monde: Monde, count: int) -> None:
    for _ in range(count):
        importer(monde)
    assert len(monde.events()) == count


@given("on note la tête du journal")
def noter_tete(monde: Monde) -> None:
    monde.anchor = monde.events()[-1].hash


@when("on importe l'annuaire")
def importer(monde: Monde) -> None:
    source = ScimExportReader(monde.pack_dir / "annuaire-demo")
    with contextlib.suppress(DirectoryImportError):
        monde.services().import_directory.execute(source)


@when(parsers.parse('on consulte l\'utilisateur "{user_name}"'))
def consulter(monde: Monde, user_name: str) -> None:
    with contextlib.suppress(UnknownMemberError):
        monde.services().directory.member(user_name)


@when(parsers.parse('on résout la configuration de "{org_unit}" avec ses secrets'))
def resoudre_avec_secrets(monde: Monde, org_unit: str) -> None:
    runtime = monde.services().runtime.execute(OrgUnitPath(org_unit))
    assert runtime.secret_paths()


@when("on modifie l'UO de l'événement 2")
def modifier(monde: Monde) -> None:
    lines = monde.lines()
    document = json.loads(lines[1])
    document["org_unit"] = "exemple-belgique"
    lines[1] = json.dumps(document, sort_keys=True, separators=(",", ":")) + "\n"
    monde.write_lines(lines)


@when("on supprime l'événement 2")
def supprimer(monde: Monde) -> None:
    lines = monde.lines()
    del lines[1]
    monde.write_lines(lines)


@when("on supprime le dernier événement")
def tronquer(monde: Monde) -> None:
    monde.write_lines(monde.lines()[:-1])


@when("on insère un événement forgé après l'événement 1")
def inserer(monde: Monde) -> None:
    first = monde.events()[0]
    lines = monde.lines()
    lines.insert(1, _line(next_event(first, _forged_entry(), datetime.now(UTC))))
    monde.write_lines(lines)


@when("on réécrit toute la chaîne après l'événement 1")
def reecrire(monde: Monde) -> None:
    events = monde.events()
    rewritten = [events[0]]
    for _ in events[1:]:
        rewritten.append(next_event(rewritten[-1], _forged_entry(), datetime.now(UTC)))
    monde.write_lines([_line(event) for event in rewritten])


@when("on vérifie le journal")
def verifier(monde: Monde) -> None:
    monde.report = build_audit_verifier(monde.pack_dir).execute()


@when("on vérifie le journal avec la tête notée")
def verifier_avec_ancre(monde: Monde) -> None:
    monde.report = build_audit_verifier(monde.pack_dir).execute(monde.anchor)


@then(parsers.parse("le journal compte {count:d} événements"))
def compte(monde: Monde, count: int) -> None:
    assert len(monde.events()) == count


@then(parsers.re(r"l'événement (?P<number>\d+) est (?P<expected>l'action .+)"))
def evenement(monde: Monde, number: str, expected: str) -> None:
    event = monde.events()[int(number) - 1]
    description = (
        f'l\'action "{event.action}" de "{event.actor}" pour l\'UO "{event.org_unit}" '
        f'du produit "{event.product}", résultat "{event.outcome}"'
    )
    assert description == expected


@then("chaque événement est horodaté et porte le hash de l'événement précédent")
def chainage(monde: Monde) -> None:
    events = monde.events()
    assert all(event.timestamp.tzinfo is not None for event in events)
    for previous, current in itertools.pairwise(events):
        assert current.previous_hash == previous.hash


@then(parsers.parse("le journal est intègre et sa tête est l'événement {number:d}"))
def integre(monde: Monde, number: int) -> None:
    assert monde.report is not None
    assert monde.report.intact, monde.report.problems
    assert monde.report.head is not None
    assert monde.report.head.sequence == number


@then("le journal est déclaré altéré")
def altere(monde: Monde) -> None:
    assert monde.report is not None
    assert not monde.report.intact


@then(
    parsers.re(
        r"une trace \"(?P<name>[^\"]+)\" porte \"intendant.uo\" = \"(?P<org_unit>[^\"]*)\" "
        r"et \"intendant.product\" = \"(?P<product>[^\"]+)\""
    )
)
def trace(monde: Monde, name: str, org_unit: str, product: str) -> None:
    attributes = [dict(s.attributes or {}) for s in monde.spans() if s.name == name]
    assert {"intendant.uo": org_unit, "intendant.product": product} in attributes, attributes


@then(
    "aucun identifiant de connexion, nom ou valeur de secret n'apparaît "
    "dans le journal, les traces et les logs"
)
def aucune_donnee_personnelle(monde: Monde, caplog: pytest.LogCaptureFixture) -> None:
    forbidden = {*_personal_data(monde.pack_dir), SECRET_VALUE, "inconnu@exemple-industries.test"}
    observed = {
        "journal": monde.log_path.read_text(encoding="utf-8"),
        "traces": "\n".join(span.to_json() for span in monde.spans()),
        # Logs de l'application et des bibliothèques qu'elle appelle ; pas ceux de pytest-bdd,
        # qui recopient le texte des étapes.
        "logs": "\n".join(
            r.getMessage() for r in caplog.records if not r.name.startswith("pytest_bdd")
        ),
    }
    assert monde.events(), "le journal doit contenir des événements"
    assert monde.spans(), "des traces doivent avoir été produites"
    leaks = [
        (where, value) for where, text in observed.items() for value in forbidden if value in text
    ]
    assert not leaks, leaks


@pytest.fixture(autouse=True)
def _capture_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)


def _personal_data(pack_dir: Path) -> set[str]:
    """Identifiants de connexion, prénoms, noms et adresses de l'export de démonstration."""
    users = json.loads((pack_dir / "annuaire-demo" / "Users.json").read_text(encoding="utf-8"))
    found: set[str] = set()
    for user in users["Resources"]:
        found.add(user["userName"])
        found.update(v for v in user.get("name", {}).values() if isinstance(v, str))
        found.update(email["value"] for email in user.get("emails", []))
    return found


def _forged_entry() -> AuditEntry:
    return AuditEntry("local:intrus", "exemple-belgique", "socle", "directory.import", "accepte")


def _line(event: AuditEvent) -> str:
    return (
        json.dumps({**event.canonical(), "hash": event.hash}, sort_keys=True, separators=(",", ":"))
        + "\n"
    )

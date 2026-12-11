"""Étapes des scénarios « Ingestion depuis un dossier surveillé et une boîte email » (S14).

Sans Redis ni S3 : registre SQLite et stockage disque dans le pack, traitement aussitôt
relevé. Les mêmes adaptateurs Redis, S3 et IMAP passent la suite de contrat.
"""

from __future__ import annotations

import io
import secrets
import shutil
from pathlib import Path

import pytest
import yaml
from pytest_bdd import given, parsers, scenarios, then, when
from reportlab.pdfgen.canvas import Canvas
from typer.testing import CliRunner

from intendant.bootstrap.cli import app
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog
from intendant.socle.audit.public import AuditEvent

pytestmark = pytest.mark.bdd

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"
SOURCES = "products.documents.sources"

scenarios("ingestion.feature")


class Monde:
    def __init__(self) -> None:
        self.pack_dir = Path()
        self.folders: dict[str, Path] = {}
        self.last_pdf = b""
        self.exit_code = -1
        self.output = ""


@pytest.fixture
def monde(monkeypatch: pytest.MonkeyPatch) -> Monde:
    for name in ("INTENDANT_REDIS_URL", "INTENDANT_S3_ENDPOINT", "INTENDANT_DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("INTENDANT_LLM_SIMULATION", "1")
    return Monde()


def _overlay(monde: Monde, org_unit: str) -> Path:
    return monde.pack_dir / "overlays" / f"{org_unit}.yaml"


def _edit(file: Path, path: str, value: object) -> None:
    document = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
    *parents, leaf = path.split(".")
    node = document
    for key in parents:
        node = node.setdefault(key, {})
    node[leaf] = value
    file.write_text(yaml.safe_dump(document, allow_unicode=True), encoding="utf-8")


def _pdf(pages: int) -> bytes:
    """PDF unique (texte aléatoire, au-delà de la taille minimale utile)."""
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pageCompression=0)
    for _ in range(pages):
        for line in range(60):
            canvas.drawString(40, 800 - 12 * line, secrets.token_hex(40))
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def _drop(
    monde: Monde, name: str, content: bytes, org_unit: str = "exemple-france/bu-services"
) -> None:
    (monde.folders[org_unit] / name).write_bytes(content)


def _events(monde: Monde) -> list[AuditEvent]:
    log = JsonlAuditLog(monde.pack_dir / ".intendant" / "audit.jsonl")
    return [event for event in log.records() if isinstance(event, AuditEvent)]


# Contexte


@given("le pack du groupe Exemple Industries")
def pack_du_groupe(monde: Monde, tmp_path: Path) -> None:
    monde.pack_dir = tmp_path / "exemple-groupe"
    shutil.copytree(DEMO_PACK, monde.pack_dir, ignore=shutil.ignore_patterns(".intendant"))


@given(parsers.parse('le dossier surveillé de "{org_unit}"'))
def dossier_surveille(monde: Monde, org_unit: str) -> None:
    folder = monde.pack_dir / "depot" / org_unit
    folder.mkdir(parents=True, exist_ok=True)
    _edit(
        _overlay(monde, org_unit),
        f"{SOURCES}.depot",
        {"kind": "dossier", "path": f"depot/{org_unit}"},
    )
    monde.folders[org_unit] = folder


@given(parsers.parse('la surcharge "{org_unit}" fixe "{path}" à {valeur:d}'))
def surcharge_fixe(monde: Monde, org_unit: str, path: str, valeur: int) -> None:
    _edit(_overlay(monde, org_unit), path, valeur)


@given(parsers.parse('la surcharge "{org_unit}" fixe le dossier "{source}" à "{chemin}"'))
def dossier_fixe(monde: Monde, org_unit: str, source: str, chemin: str) -> None:
    _edit(_overlay(monde, org_unit), f"{SOURCES}.{source}.path", chemin)


@given(
    parsers.parse('la source "{source}" de "{org_unit}" limitée à {quota:d} documents par heure')
)
def source_limitee(monde: Monde, source: str, org_unit: str, quota: int) -> None:
    _edit(_overlay(monde, org_unit), f"{SOURCES}.{source}.quota_per_hour", quota)


@given(parsers.parse('une source "{source}" de "{org_unit}" vers un dossier qui n\'existe pas'))
def source_absente(monde: Monde, source: str, org_unit: str) -> None:
    _edit(
        _overlay(monde, org_unit),
        f"{SOURCES}.{source}",
        {"kind": "dossier", "path": f"depot/{org_unit}/absent"},
    )


# Dépôts


@given(parsers.parse('une facture PDF de {pages:d} pages déposée sous le nom "{nom}"'))
def facture_deposee(monde: Monde, pages: int, nom: str) -> None:
    monde.last_pdf = _pdf(pages)
    _drop(monde, nom, monde.last_pdf)


@given(parsers.parse('la même facture déposée à nouveau sous le nom "{nom}"'))
def meme_facture(monde: Monde, nom: str) -> None:
    _drop(monde, nom, monde.last_pdf)


@given(parsers.parse('une facture PDF de {pages:d} pages déposée pour "{premiere}" et "{seconde}"'))
def facture_deux_uo(monde: Monde, pages: int, premiere: str, seconde: str) -> None:
    content = _pdf(pages)
    for org_unit in (premiere, seconde):
        _drop(monde, "facture.pdf", content, org_unit)


@given(parsers.parse("{nombre:d} factures PDF différentes déposées"))
def factures_differentes(monde: Monde, nombre: int) -> None:
    for index in range(nombre):
        _drop(monde, f"facture-{index}.pdf", _pdf(2))


@given(parsers.parse('un exécutable déposé sous le nom "{nom}"'))
def executable(monde: Monde, nom: str) -> None:
    _drop(monde, nom, b"MZ\x90\x00" + secrets.token_bytes(20_000))


@given(parsers.parse('une facture PDF de {pages:d} pages déposé sous le nom "{nom}"'))
def longue_facture(monde: Monde, pages: int, nom: str) -> None:
    _drop(monde, nom, _pdf(pages))


@given(parsers.parse('un PDF de {taille:d} Mio déposé sous le nom "{nom}"'))
def gros_pdf(monde: Monde, taille: int, nom: str) -> None:
    _drop(monde, nom, b"%PDF-1.7\n" + b"0" * (taille * 1024 * 1024))


# Actions


@given(parsers.parse('on relève les sources de "{org_unit}"'))
@when(parsers.parse('on relève les sources de "{org_unit}"'))
@then(parsers.parse('on relève les sources de "{org_unit}"'))
def releve(monde: Monde, org_unit: str) -> None:
    result = CliRunner().invoke(app, ["documents", "ingest", str(monde.pack_dir), "--ou", org_unit])
    monde.exit_code, monde.output = result.exit_code, result.output


@when("on valide le pack")
def valide(monde: Monde) -> None:
    result = CliRunner().invoke(app, ["pack", "validate", str(monde.pack_dir)])
    monde.exit_code, monde.output = result.exit_code, result.output


# Résultats


@then(parsers.parse("la relève se termine avec le code {code:d}"))
def code_de_sortie(monde: Monde, code: int) -> None:
    assert monde.exit_code == code, monde.output


@then(parsers.parse('"{nom}" est classé dans "{dossier}"'))
def classe(monde: Monde, nom: str, dossier: str) -> None:
    folder = monde.folders["exemple-france/bu-services"]
    assert (folder / dossier / nom).exists(), monde.output
    assert not (folder / nom).exists()


@then(
    parsers.parse(
        '{nombre:d} traitement "{workflow}" est en attente d\'extraction pour "{org_unit}"'
    )
)
@then(
    parsers.parse(
        '{nombre:d} traitements "{workflow}" sont en attente d\'extraction pour "{org_unit}"'
    )
)
def traitements(monde: Monde, nombre: int, workflow: str, org_unit: str) -> None:
    started = [e for e in _events(monde) if e.action == "workflow.start" and e.org_unit == org_unit]
    assert [e.outcome for e in started] == ["en_attente"] * nombre, monde.output
    assert all(e.resource.startswith(f"{workflow}-") for e in started)


@then(parsers.parse('aucun traitement "{workflow}" n\'a démarré'))
def aucun_traitement(monde: Monde, workflow: str) -> None:
    assert not [e for e in _events(monde) if e.resource.startswith(f"{workflow}-")]


@then(parsers.parse('le document est stocké sous le préfixe de "{org_unit}"'))
def stocke(monde: Monde, org_unit: str) -> None:
    stored = list((monde.pack_dir / ".intendant" / "documents" / org_unit).iterdir())
    assert [path.read_bytes() for path in stored] == [monde.last_pdf]


@then(parsers.parse('l\'audit contient un événement "{action}"'))
def evenement(monde: Monde, action: str) -> None:
    assert action in {e.action for e in _events(monde)}


@then(parsers.parse('l\'audit contient un refus pour la raison "{raison}"'))
def refus(monde: Monde, raison: str) -> None:
    refusals = [e for e in _events(monde) if e.action == "documents.ingestion.refuse"]
    assert [e.outcome for e in refusals] == [raison]
    assert all(e.resource.startswith("depot/") for e in refusals)


@then(parsers.parse("{nombre:d} fichier reste dans le dossier surveillé"))
def reste(monde: Monde, nombre: int) -> None:
    folder = monde.folders["exemple-france/bu-services"]
    assert (
        len([p for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")]) == nombre
    )


@given(parsers.parse('la surcharge "{org_unit}" déclare une boîte IMAP vers "{hote}"'))
def boite_de_bu(monde: Monde, org_unit: str, hote: str) -> None:
    _edit(
        _overlay(monde, org_unit),
        f"{SOURCES}.boite",
        {"kind": "imap", "host": hote, "user": "u", "password": "env://IMAP_FACTURES_DE"},
    )


@then(parsers.parse('le pack est refusé pour "{path}"'))
def pack_refuse(monde: Monde, path: str) -> None:
    assert monde.exit_code == 1, monde.output
    assert path in monde.output

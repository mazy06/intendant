"""Étapes des scénarios « Lecture sans LLM des factures électroniques » (S15).

Les factures viennent du générateur de démonstration (S10) ; la précision champ par champ
est mesurée par la suite de contrat du lecteur sur tout le jeu.
"""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pypdf
import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from intendant.bootstrap.services import (
    WORKFLOW_STORE,
    build_demo_generator,
    build_workflow_services,
)
from intendant.demo.domain.documents import DefectKind
from intendant.socle.orchestration.domain.run import RunStatus
from intendant.socle.orchestration.infrastructure.checkpointers import sqlite_store
from tests.bdd.steps import test_ingestion as ingestion
from tests.bdd.steps.test_ingestion import Monde, _drop, _events

pytestmark = pytest.mark.bdd

scenarios("factures_electroniques.feature")

# Fixture et étapes de l'ingestion (S14), enregistrées pour cette fonctionnalité.
monde = ingestion.monde
given("le pack du groupe Exemple Industries")(ingestion.pack_du_groupe)
given(parsers.parse('le dossier surveillé de "{org_unit}"'))(ingestion.dossier_surveille)
when(parsers.parse('on relève les sources de "{org_unit}"'))(ingestion.releve)


@pytest.fixture(scope="module")
def jeu(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[dict[str, Any]]]:
    out = tmp_path_factory.mktemp("demo")
    build_demo_generator().execute("eti-standard", 42, out, {k.value: 0 for k in DefectKind})
    lines = (out / "verite-terrain/documents.jsonl").read_text(encoding="utf-8").splitlines()
    return out, [json.loads(line) for line in lines]


def _document(jeu: tuple[Path, list[dict[str, Any]]], kind: str, fmt: str) -> bytes:
    root, truths = jeu
    truth = next(t for t in truths if t["type"] == kind and t["format"] == fmt)
    return (root / (truth["xml"] or truth["fichier"])).read_bytes()


def _run(monde: Monde) -> tuple[str, Any]:
    started = [e for e in _events(monde) if e.action == "workflow.start"]
    assert len(started) == 1, monde.output
    services = build_workflow_services(monde.pack_dir)
    try:
        return started[0].resource, services.runs.execute(started[0].resource)
    finally:
        services.close()


# Dépôts


@given(parsers.parse('une facture électronique "{fmt}" du générateur déposée'))
def facture_electronique(monde: Monde, jeu: tuple[Path, list[dict[str, Any]]], fmt: str) -> None:
    content = _document(jeu, "facture", fmt)
    _drop(monde, "facture." + ("pdf" if content.startswith(b"%PDF") else "xml"), content)


@given(parsers.parse('un avoir électronique "{fmt}" du générateur déposé'))
def avoir_electronique(monde: Monde, jeu: tuple[Path, list[dict[str, Any]]], fmt: str) -> None:
    _drop(monde, "avoir.xml", _document(jeu, "avoir", fmt))


@given("une facture PDF ordinaire du générateur déposée")
def pdf_ordinaire(monde: Monde, jeu: tuple[Path, list[dict[str, Any]]]) -> None:
    _drop(monde, "facture.pdf", _document(jeu, "facture", "pdf"))


@given("une Factur-X dont le PDF visible est celui d'une autre facture")
def facturx_incoherente(monde: Monde, jeu: tuple[Path, list[dict[str, Any]]]) -> None:
    embedded = pypdf.PdfReader(io.BytesIO(_document(jeu, "facture", "factur-x")))
    xml = next(a.content for a in embedded.attachment_list if a.name == "factur-x.xml")
    writer = pypdf.PdfWriter(
        clone_from=pypdf.PdfReader(io.BytesIO(_document(jeu, "facture", "pdf")))
    )
    writer.add_attachment("factur-x.xml", xml)
    out = io.BytesIO()
    writer.write(out)
    _drop(monde, "facture.pdf", out.getvalue())


@given(parsers.parse('un XML de facture qui déclare une entité externe vers "{chemin}"'))
def xml_piege(monde: Monde, chemin: str) -> None:
    padding = "<!-- " + "x" * 2000 + " -->"
    trapped = (
        f'<?xml version="1.0"?>{padding}<!DOCTYPE r [<!ENTITY x SYSTEM "file://{chemin}">]>'
        '<rsm:CrossIndustryInvoice xmlns:rsm="urn:un:unece:uncefact:data:standard:'
        'CrossIndustryInvoice:100">&x;</rsm:CrossIndustryInvoice>'
    )
    _drop(monde, "facture.xml", trapped.encode())


# Résultats


@then("le traitement passe par les contrôles déterministes")
def controles_declenches(monde: Monde) -> None:
    run_id, _ = _run(monde)
    assert any(
        event.action == "workflow.step" and event.resource == f"{run_id}/controles_deterministes"
        for event in _events(monde)
    )


def attente_controles(monde: Monde) -> None:
    controles_declenches(monde)
    _, state = _run(monde)
    assert state.status is RunStatus.EN_ATTENTE
    assert state.step in {"attente_validation", "attente_revue_controles"}


@then("le traitement du document est en attente d'extraction")
def attente_extraction(monde: Monde) -> None:
    _, state = _run(monde)
    assert (state.status, state.step) == (RunStatus.EN_ATTENTE, "attente_extraction")


@then("le traitement du document est terminé sans attente")
def termine(monde: Monde) -> None:
    _, state = _run(monde)
    assert state.status is RunStatus.TERMINE


@then(parsers.parse('l\'audit contient la lecture "{resultat}" au format "{code}"'))
def lecture_auditee(monde: Monde, resultat: str, code: str) -> None:
    readings = [e for e in _events(monde) if e.action.startswith("documents.lecture.")]
    assert [(e.action, e.outcome) for e in readings] == [(f"documents.lecture.{resultat}", code)]
    assert readings[0].resource.startswith("depot/")


@then(parsers.parse('le traitement porte la revue humaine "{revue}"'))
def revue_humaine(monde: Monde, revue: str) -> None:
    run_id, _ = _run(monde)
    store = sqlite_store(monde.pack_dir / WORKFLOW_STORE)
    try:
        saved = store.saver.get_tuple({"configurable": {"thread_id": run_id}})
    finally:
        store.close()
    assert saved is not None
    assert revue in saved.checkpoint["channel_values"]["data"]["revues"]


@then(parsers.parse('l\'audit ne contient pas "{texte}"'))
def audit_sans(monde: Monde, texte: str) -> None:
    log = (monde.pack_dir / ".intendant" / "audit.jsonl").read_text(encoding="utf-8")
    assert texte not in log

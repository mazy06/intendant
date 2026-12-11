"""Parcours S16 par la relève réelle, avec PDF, pack et passerelle réels."""

from __future__ import annotations

import io
import json
from decimal import Decimal
from typing import Any

import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from reportlab.pdfgen.canvas import Canvas

from intendant.bootstrap import services
from intendant.socle.llm.domain.gateway import ModelSpec
from intendant.socle.llm.public import Prompt, ProviderAnswer
from intendant.socle.orchestration.infrastructure.checkpointers import sqlite_store
from tests.bdd.steps import test_factures_electroniques as lecture
from tests.bdd.steps import test_ingestion as ingestion
from tests.bdd.steps.test_ingestion import Monde, _drop, _edit, _events, _overlay

pytestmark = pytest.mark.bdd
scenarios("extraction_pdf.feature")

monde = ingestion.monde
UNIT = "exemple-france/bu-services"
given("le pack du groupe Exemple Industries")(ingestion.pack_du_groupe)
given(parsers.parse('le dossier surveillé de "{org_unit}"'))(ingestion.dossier_surveille)
when(parsers.parse('on relève les sources de "{org_unit}"'))(ingestion.releve)
then("le traitement du document est en attente de contrôles")(lecture.attente_controles)

CHAMPS = {
    "numero": ("F-42", "Facture F-42"),
    "date": ("2026-03-01", "Date 01/03/2026"),
    "fournisseur_nom": ("Exemple SA", "Exemple SA"),
    "total_ht": ("100.00", "Total HT 100,00"),
    "total_tva": ("20.00", "TVA 20,00"),
    "total_ttc": ("120.00", "Total TTC 120,00"),
    "devise": ("EUR", "Devise EUR"),
}


class Rejeu:
    def __init__(self) -> None:
        self.reponses: list[str] = []
        self.appels: list[tuple[str, Prompt]] = []

    def complete(self, model: ModelSpec, prompt: Prompt, max_output_tokens: int) -> ProviderAnswer:
        assert max_output_tokens > 0
        self.appels.append((model.id, prompt))
        assert self.reponses, "appel inattendu au fournisseur"
        return ProviderAnswer(self.reponses.pop(0), 200, 150)


@pytest.fixture(autouse=True)
def rejeu(monkeypatch: pytest.MonkeyPatch) -> Rejeu:
    modele = Rejeu()
    original = services.build_llm_gateway

    def construire(*args: Any, **kwargs: Any) -> Any:
        return original(*args, **kwargs, provider=modele)

    monkeypatch.setattr(services, "build_llm_gateway", construire)
    return modele


@given(parsers.parse('une facture PDF texte portant le numéro "{numero}" déposée'))
def depot(monde: Monde, numero: str) -> None:
    out = io.BytesIO()
    canvas = Canvas(out, pagesize=(300, 400), invariant=True)
    for index, (_, texte) in enumerate(CHAMPS.values()):
        canvas.drawString(30, 370 - index * 30, texte.replace("F-42", numero))
    canvas.save()
    _drop(monde, "facture.pdf", out.getvalue())


@given("une route sensible pour le traitement des factures")
def route(monde: Monde) -> None:
    _edit(_overlay(monde, UNIT), "llm.sensitive_tasks", "claude-sonnet-5-5")


@given("une référence de commande obligatoire dans la BU Services")
def commande_obligatoire(monde: Monde) -> None:
    _edit(_overlay(monde, UNIT), "products.documents.types.facture.fields.required", ["commande"])


def _reponses(rejeu: Rejeu, total: str) -> None:
    valeurs = {champ: valeur for champ, (valeur, _) in CHAMPS.items()}
    valeurs["total_ttc"] = total
    preuves = {
        champ: {"confiance": 0.96, "citations": [{"page": 1, "texte": texte}]}
        for champ, (_, texte) in CHAMPS.items()
    }
    rejeu.reponses[:] = [
        json.dumps({"type": "facture", "piece_unique": True}),
        json.dumps({"champs": valeurs, "preuves": preuves}),
    ]


@given("des réponses rejouées qui classent et extraient la facture avec ses preuves")
def modele_nominal(rejeu: Rejeu) -> None:
    _reponses(rejeu, "120.00")


@given("des réponses rejouées qui inventent le total TTC")
def modele_invente(rejeu: Rejeu) -> None:
    _reponses(rejeu, "999.99")


def _resultat(monde: Monde) -> dict[str, Any]:
    run_id, _ = lecture._run(monde)
    store = sqlite_store(monde.pack_dir / services.WORKFLOW_STORE)
    try:
        saved = store.saver.get_tuple({"configurable": {"thread_id": run_id}})
        assert saved is not None
        return dict(saved.checkpoint["channel_values"]["data"])
    finally:
        store.close()


@then(parsers.parse('le numéro extrait est "{numero}" et sa preuve pointe vers la page {page:d}'))
def preuve(monde: Monde, numero: str, page: int) -> None:
    data = _resultat(monde)
    assert data["champs"]["numero"] == numero
    preuve_numero = data["preuves"]["numero"]
    assert preuve_numero["confiance"] == 0.96
    zone = preuve_numero["zones"][0]
    assert zone["page"] == page
    gauche, haut, droite, bas = zone["boite"]
    assert 0 <= gauche < droite <= 300
    assert 0 <= haut < bas <= 400


@then(parsers.parse('le document est signalé pour le motif "{motif}"'))
def blocage(monde: Monde, motif: str) -> None:
    _, state = lecture._run(monde)
    assert state.step != "attente_controles"
    data = _resultat(monde)
    assert data.get("motif_extraction") == motif
    assert "champs" not in data


@then("le coût de la classification et de l'extraction est imputé au document")
def cout(monde: Monde, rejeu: Rejeu) -> None:
    events = [event for event in _events(monde) if event.action == "llm.complete"]
    assert [event.org_unit for event in events] == [UNIT, UNIT]
    total = sum(dict(event.details)["cout_micro_eur"] for event in events)
    assert Decimal(_resultat(monde)["cout_llm_eur"]) == Decimal(total) / 1_000_000 > 0
    assert len(rejeu.appels) == 2


@then("aucun appel n'est envoyé au fournisseur")
def aucun_appel(rejeu: Rejeu) -> None:
    assert not rejeu.appels


@when("on reçoit et relève à nouveau la même facture")
def rejeu_de_la_releve(monde: Monde) -> None:
    original = monde.folders[UNIT] / "traites" / "facture.pdf"
    _drop(monde, "rejeu.pdf", original.read_bytes())
    ingestion.releve(monde, UNIT)
    assert monde.exit_code == 0, monde.output
    assert any(event.action == "documents.ingestion.doublon" for event in _events(monde))


@given("la même facture déposée dans l'entité allemande")
def depot_allemand(monde: Monde) -> None:
    content = (monde.folders[UNIT] / "facture.pdf").read_bytes()
    _drop(monde, "facture.pdf", content, "exemple-deutschland/bu-equipements")


@then("les deux appels passent par le modèle local de l'entité allemande")
def routage_allemand(rejeu: Rejeu) -> None:
    assert [model for model, _ in rejeu.appels] == ["local/modele-heberge-en-allemagne"] * 2

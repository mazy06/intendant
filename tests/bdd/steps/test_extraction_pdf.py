"""Parcours S16 par la relève réelle, avec PDF, pack et passerelle réels."""

from __future__ import annotations

import io
import json
import subprocess
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from decimal import Decimal
from functools import partial
from threading import Barrier
from typing import Any

import pypdf
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from pytest_bdd import given, parsers, scenarios, then, when
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from intendant.bootstrap import ingestion as composition_ingestion
from intendant.bootstrap import services
from intendant.documents.domain.ingestion import IngestionJob, Mime, fingerprint, storage_key
from intendant.documents.entrypoints.http import build_documents_router
from intendant.documents.infrastructure.extraction_ocr import TesseractOcr
from intendant.socle.identite.public import Identity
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
MEMORY_VAT = "FR15000000001"
MEMORY_REF = "correction-1a17f0e2c119de01"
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
FACTUR_X_INCOMPLETE = b"""
<rsm:CrossIndustryInvoice
 xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
 xmlns:ram="urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"
 xmlns:udt="urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100">
 <rsm:ExchangedDocument>
  <ram:ID>F-42</ram:ID><ram:TypeCode>380</ram:TypeCode>
  <ram:IssueDateTime><udt:DateTimeString format="102">20260301</udt:DateTimeString>
  </ram:IssueDateTime>
 </rsm:ExchangedDocument>
 <rsm:SupplyChainTradeTransaction>
  <ram:ApplicableHeaderTradeAgreement>
   <ram:SellerTradeParty><ram:Name>Exemple SA</ram:Name></ram:SellerTradeParty>
  </ram:ApplicableHeaderTradeAgreement>
  <ram:ApplicableHeaderTradeSettlement>
   <ram:InvoiceCurrencyCode>EUR</ram:InvoiceCurrencyCode>
   <ram:SpecifiedTradeSettlementHeaderMonetarySummation>
    <ram:TaxBasisTotalAmount>100.00</ram:TaxBasisTotalAmount>
    <ram:GrandTotalAmount>125.00</ram:GrandTotalAmount>
   </ram:SpecifiedTradeSettlementHeaderMonetarySummation>
  </ram:ApplicableHeaderTradeSettlement>
 </rsm:SupplyChainTradeTransaction>
</rsm:CrossIndustryInvoice>
""".strip()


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
    route_unit(monde, UNIT)


@given(parsers.parse('une route sensible pour le traitement des factures dans "{org_unit}"'))
def route_unit(monde: Monde, org_unit: str) -> None:
    _edit(_overlay(monde, org_unit), "llm.sensitive_tasks", "claude-sonnet-5-5")


@given("une référence de commande obligatoire dans la BU Services")
def commande_obligatoire(monde: Monde) -> None:
    _edit(_overlay(monde, UNIT), "products.documents.types.facture.fields.required", ["commande"])


def _reponses(rejeu: Rejeu, total: str, page: int = 1) -> None:
    valeurs = {champ: valeur for champ, (valeur, _) in CHAMPS.items()}
    valeurs["total_ttc"] = total
    preuves = {
        champ: {"confiance": 0.96, "citations": [{"page": page, "texte": texte}]}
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


@given("des réponses rejouées qui placent les preuves de la facture en page 2")
def modele_mixte(rejeu: Rejeu) -> None:
    _reponses(rejeu, "120.00", page=2)


def _deposer_scan(monde: Monde, *, mixte: bool) -> None:
    out = io.BytesIO()
    canvas = Canvas(out, pagesize=(300, 400), invariant=True)
    if mixte:
        canvas.drawString(30, 370, "Courrier d'accompagnement")
        canvas.showPage()
    with Image.new("RGB", (300, 400), "white") as image:
        draw = ImageDraw.Draw(image)
        for index, (_, texte) in enumerate(CHAMPS.values()):
            draw.text((30, 30 + index * 30), texte, fill="black")
        canvas.drawImage(ImageReader(image), 0, 0)
    canvas.save()
    _drop(monde, "facture.pdf", out.getvalue())


@given("une facture PDF scannée sans couche texte")
def depot_scan(monde: Monde) -> None:
    _deposer_scan(monde, mixte=False)


@given("une facture PDF scannée précédée d'une page de texte")
def depot_mixte(monde: Monde) -> None:
    _deposer_scan(monde, mixte=True)


@given(parsers.parse('une facture scannée déposée en "{format}"'))
def depot_image(monde: Monde, format: str) -> None:
    (monde.folders[UNIT] / "facture.pdf").unlink()
    out = io.BytesIO()
    with Image.effect_noise((480, 600), 8) as image:
        draw = ImageDraw.Draw(image)
        for index, (_, texte) in enumerate(CHAMPS.values(), 1):
            draw.text((70, index * 65), texte, fill=0)
        image.save(out, format=format)
    _drop(monde, "facture." + format.lower(), out.getvalue())


@given("une Factur-X dont le XML n'indique pas la TVA et dont le PDF affiche un autre total")
def depot_factur_x(monde: Monde) -> None:
    fichier = monde.folders[UNIT] / "facture.pdf"
    writer = pypdf.PdfWriter(clone_from=pypdf.PdfReader(io.BytesIO(fichier.read_bytes())))
    writer.add_attachment("factur-x.xml", FACTUR_X_INCOMPLETE)
    out = io.BytesIO()
    writer.write(out)
    fichier.write_bytes(out.getvalue())


@given("la facture électronique incomplète déposée sans PDF")
def depot_xml(monde: Monde) -> None:
    (monde.folders[UNIT] / "facture.pdf").unlink()
    _drop(monde, "facture.xml", FACTUR_X_INCOMPLETE)


def _complement(rejeu: Rejeu, *, tva: str) -> None:
    preuves = {
        champ: {"confiance": 0.96, "citations": [{"page": 1, "texte": CHAMPS[champ][1]}]}
        for champ in ("total_tva", "total_ttc")
    }
    rejeu.reponses[:] = [
        json.dumps(
            {
                "piece_unique": True,
                "champs": {"total_tva": tva, "total_ttc": "120.00"},
                "preuves": preuves,
            }
        )
    ]


@given("une réponse rejouée qui complète la TVA mais propose aussi le total du PDF")
def complement_valide(rejeu: Rejeu) -> None:
    _complement(rejeu, tva="20.00")


@given("une réponse rejouée dont la TVA ne correspond pas au PDF")
def complement_invalide(rejeu: Rejeu) -> None:
    _complement(rejeu, tva="21.00")


@given("une réponse rejouée qui signale plusieurs pièces possibles")
def complement_ambigu(rejeu: Rejeu) -> None:
    rejeu.reponses[:] = [json.dumps({"piece_unique": False})]


@given("un résultat OCR rejoué pour la page scannée", target_fixture="appels_ocr")
def ocr_rejoue(monkeypatch: pytest.MonkeyPatch) -> list[bytes]:
    appels: list[bytes] = []

    def run(
        command: list[str], *, input: bytes, **kwargs: Any
    ) -> subprocess.CompletedProcess[bytes]:
        appels.append(input)
        assert command[0] == "tesseract"
        assert command[-1] == "tsv"
        assert "deu" in command[command.index("-l") + 1]
        assert kwargs["timeout"] > 0
        assert input.startswith(b"\x89PNG")
        lignes = [
            "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\t"
            "left\ttop\twidth\theight\tconf\ttext"
        ]
        for ligne, (_, texte) in enumerate(CHAMPS.values(), 1):
            for position, mot in enumerate(texte.split(), 1):
                lignes.append(
                    f"5\t1\t1\t1\t{ligne}\t{position}\t"
                    f"{position * 70}\t{ligne * 65}\t60\t25\t96\t{mot}"
                )
        return subprocess.CompletedProcess(command, 0, "\n".join(lignes).encode())

    monkeypatch.setattr(composition_ingestion, "TesseractOcr", lambda: TesseractOcr(run=run))
    return appels


@given("un OCR local qui dépasse son délai")
def ocr_expire(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        raise subprocess.TimeoutExpired(command, kwargs["timeout"])

    monkeypatch.setattr(composition_ingestion, "TesseractOcr", lambda: TesseractOcr(run=run))


@then("seule la page scannée a été envoyée à l'OCR local")
def un_seul_appel_ocr(appels_ocr: list[bytes]) -> None:
    assert len(appels_ocr) == 1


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


@then("la preuve du numéro est située en pixels sur l'image originale")
def preuve_image(monde: Monde) -> None:
    data = _resultat(monde)
    assert data["champs"]["numero"] == "F-42"
    assert data["preuves"]["numero"]["zones"] == [
        {"page": 1, "boite": [70, 65, 200, 90], "unite": "px"}
    ]


@then("le complément conserve le type, les valeurs et la revue issus du XML")
def autorite_xml(monde: Monde) -> None:
    data = _resultat(monde)
    assert data["format"] == "factur-x"
    assert data["type"] == "facture"
    assert data["champs"]["total_ttc"] == "125.00"
    assert data["champs"]["total_tva"] == "20.00"
    assert data["revues"] == ["incoherence_pdf_xml"]
    assert data["incoherences"] == ["total_ttc"]
    assert "manquants" not in data
    assert data["preuves"]["total_ttc"] == {"origine": "xml", "zones": []}
    assert data["preuves"]["numero"]["origine"] == "xml"
    assert data["preuves"]["numero"]["zones"][0]["page"] == 1
    assert data["preuves"]["total_tva"]["zones"][0]["page"] == 1


@then("seul un appel d'extraction a été envoyé au modèle")
def extraction_seule(rejeu: Rejeu) -> None:
    [(_, prompt)] = rejeu.appels
    assert "total_ttc" in json.loads(prompt.data)["champs_deja_lus"]


@then("la valeur XML est conservée dans un résultat partiel avec sa revue")
def resultat_partiel(monde: Monde) -> None:
    data = _resultat(monde)
    assert "champs" not in data
    assert "incoherence_pdf_xml" in data["revues"]
    assert data["resultat_partiel"]["champs"]["total_ttc"] == "125.00"
    assert data["resultat_partiel"]["preuves"]["total_ttc"] == {"origine": "xml", "zones": []}
    assert Decimal(data["cout_llm_eur"]) > 0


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


@given("un lot PDF de deux factures séparées par une page de garde")
def depot_lot(monde: Monde) -> None:
    _deposer_lot(monde, page_blanche=False)


@given("un lot PDF de deux factures séparées par une page de garde blanche")
def depot_lot_blanche(monde: Monde) -> None:
    _deposer_lot(monde, page_blanche=True)


@given("deux factures affichées sur une seule page")
def deux_factures_meme_page(monde: Monde) -> None:
    out = io.BytesIO()
    canvas = Canvas(out, pagesize=(300, 400), invariant=True)
    canvas.drawString(30, 370, "Facture F-42")
    canvas.drawString(30, 170, "Facture F-43")
    canvas.save()
    _drop(monde, "facture.pdf", out.getvalue())


def _deposer_lot(monde: Monde, *, page_blanche: bool) -> None:
    out = io.BytesIO()
    canvas = Canvas(out, pagesize=(300, 400), invariant=True)
    for index, (_, texte) in enumerate(CHAMPS.values()):
        canvas.drawString(30, 370 - index * 30, texte)
    canvas.showPage()
    canvas.drawString(30, 370, "Suite de F-42")
    canvas.showPage()
    if not page_blanche:
        canvas.drawString(30, 370, "Page de garde")
    canvas.showPage()
    for index, (_, texte) in enumerate(CHAMPS.values()):
        canvas.drawString(30, 370 - index * 30, texte.replace("F-42", "F-43"))
    canvas.save()
    _drop(monde, "facture.pdf", out.getvalue())


def _plan_lot() -> dict[str, Any]:
    return {
        "piece_unique": False,
        "plages": [
            {"debut": 1, "fin": 2, "type": "facture", "numero": "F-42", "ancre": "Facture F-42"},
            {"debut": 3, "fin": 3, "type": None},
            {"debut": 4, "fin": 4, "type": "facture", "numero": "F-43", "ancre": "Facture F-43"},
        ],
    }


def _rejouer_lot(rejeu: Rejeu, *, citation_externe: bool = False) -> None:
    _reponses(rejeu, "120.00", page=1)
    premiere = rejeu.reponses[1]
    _reponses(rejeu, "120.00", page=4)
    seconde = json.loads(rejeu.reponses[1].replace("F-42", "F-43"))
    if citation_externe:
        seconde["preuves"]["total_ttc"]["citations"][0]["page"] = 1
    rejeu.reponses[:] = [json.dumps(_plan_lot()), premiere, json.dumps(seconde)]


@given("un découpage rejoué avec des preuves propres à chaque facture")
def lot_valide(rejeu: Rejeu) -> None:
    _rejouer_lot(rejeu)


@given("un découpage rejoué dont le montant de la seconde pièce cite la première")
def lot_avec_citation_externe(rejeu: Rejeu) -> None:
    _rejouer_lot(rejeu, citation_externe=True)


@given(parsers.parse('un découpage rejoué "{motif}"'))
def lot_ambigu(rejeu: Rejeu, motif: str) -> None:
    plan = _plan_lot()
    plages = plan["plages"]
    if motif == "déclaré ambigu":
        plan["ambigu"] = True
    elif motif == "avec plages superposées":
        plages[0]["fin"] = 3
    elif motif == "avec une page oubliée":
        del plages[1]
    else:
        plages[2]["ancre"] = "Facture F-99"
    rejeu.reponses[:] = [json.dumps(plan)]


@given("un découpage rejoué qui attribue la même page aux deux factures")
def plan_meme_page(rejeu: Rejeu) -> None:
    plan = _plan_lot()
    first, _, second = plan["plages"]
    plan["plages"] = [{**part, "debut": 1, "fin": 1} for part in (first, second)]
    rejeu.reponses[:] = [json.dumps(plan)]


@then("les deux pièces et la page de garde gardent leur position dans le PDF original")
def lot_decoupe(monde: Monde, rejeu: Rejeu) -> None:
    data = _resultat(monde)
    assert data["pages_hors_piece"] == [{"debut": 3, "fin": 3}]
    first, second = data["pieces"]
    assert first["id"] != second["id"]
    assert [
        (p["debut"], p["fin"], p["champs"]["numero"], p["preuves"]["numero"]["zones"][0]["page"])
        for p in (first, second)
    ] == [(1, 2, "F-42", 1), (4, 4, "F-43", 4)]
    prompts = [json.loads(prompt.data) for _, prompt in rejeu.appels[1:]]
    assert [(p["premiere_page"], len(p["pages"])) for p in prompts] == [(1, 2), (4, 1)]
    costs = [
        dict(e.details)["cout_micro_eur"] for e in _events(monde) if e.action == "llm.complete"
    ]
    assert Decimal(data["cout_llm_eur"]) == Decimal(sum(costs)) / 1_000_000 > 0


@contextmanager
def _client_pieces(monde: Monde) -> Iterator[TestClient]:
    env = {"OTEL_SDK_DISABLED": "true"}
    workflow = services.build_workflow_services(monde.pack_dir, env)
    store = composition_ingestion.document_store(monde.pack_dir, env)
    app = FastAPI()
    app.include_router(
        build_documents_router(
            lambda: Identity("demo", "admin@intendant.test"),
            lambda _: {UNIT},
            partial(workflow.inspect_runs, "document_recu"),
            lambda: _events(monde),
            inspect_run=partial(workflow.inspect_run, "document_recu"),
            read_file=store.get,
        )
    )
    try:
        with TestClient(app) as client:
            yield client
    finally:
        workflow.close()


@then("chaque pièce est consultable sur sa plage dans le PDF conservé")
def lot_consultable(monde: Monde) -> None:
    original = (monde.folders[UNIT] / "traites" / "facture.pdf").read_bytes()
    with _client_pieces(monde) as client:
        response = client.get("/v1/pieces-recues")
        response.raise_for_status()
        pieces = response.json()["pieces"]
        assert [(p["reference"], p["plage_pdf"]) for p in pieces] == [
            ("F-42", {"debut": 1, "fin": 2}),
            ("F-43", {"debut": 4, "fin": 4}),
        ]
        for piece in pieces:
            assert client.get(f"/v1/pieces-recues/{piece['id']}/original").content == original
        unknown = pieces[0]["id"].partition("--")[0] + "--" + "0" * 32
        assert client.get(f"/v1/pieces-recues/{unknown}/original").status_code == 404


@then("la relève du même lot conserve les références sans nouvel appel au modèle")
def rejeu_lot(monde: Monde, rejeu: Rejeu) -> None:
    initial = _resultat(monde)
    rejeu_de_la_releve(monde)
    assert _resultat(monde) == initial
    assert len(rejeu.appels) == 3


@then("le lot reste en attente de revue avec son original")
def lot_en_revue(monde: Monde) -> None:
    _, state = lecture._run(monde)
    assert state.step == "attente_revue_lot"
    result = _resultat(monde)
    assert result["motif_extraction"] == "lot_ambigu"
    assert result["revues"] == ["lot_ambigu"]
    assert "pieces" not in result
    assert (monde.folders[UNIT] / "traites" / "facture.pdf").read_bytes().startswith(b"%PDF-")
    with _client_pieces(monde) as client:
        [lot] = client.get("/v1/pieces-recues").json()["pieces"]
        assert lot["statut"] == "a_revoir"
        assert "limites entre les pièces" in lot["motif"]
        assert client.get(f"/v1/pieces-recues/{lot['id']}/original").status_code == 200


@then("la classification est le seul appel envoyé au modèle")
def classification_seule(rejeu: Rejeu) -> None:
    assert len(rejeu.appels) == 1


@then("aucune pièce du lot n'est publiée")
def aucune_piece(monde: Monde) -> None:
    assert "pieces" not in _resultat(monde)


@when("deux travailleurs traitent simultanément le même lot")
def deux_workers(monde: Monde) -> None:
    content = (monde.folders[UNIT] / "facture.pdf").read_bytes()
    digest = fingerprint(content)
    key = storage_key(UNIT, digest)
    env = {"OTEL_SDK_DISABLED": "true", "INTENDANT_ACTOR": "local:worker"}
    composition_ingestion.document_store(monde.pack_dir, env).put(key, content, Mime.PDF)
    job = IngestionJob(UNIT, "depot", digest, key, Mime.PDF)
    barrier = Barrier(2, timeout=10)

    def process() -> str:
        worker = composition_ingestion.build_ingestion_services(monde.pack_dir, env)
        try:
            barrier.wait()
            return worker.process.execute(job)
        finally:
            worker.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(process)
        second = pool.submit(process)
        assert first.result(timeout=15) == second.result(timeout=15)


def _factur_x_memoire(
    monde: Monde, org_unit: str, *, visible: bool = True, multiple: bool = False
) -> None:
    out = io.BytesIO()
    canvas = Canvas(out, pagesize=(300, 400), invariant=True)
    for index, (_, label) in enumerate(CHAMPS.values()):
        canvas.drawString(30, 370 - index * 30, label.replace("120,00", "125,00"))
    if visible:
        canvas.drawString(30, 150, f"TVA fournisseur {MEMORY_VAT}")
    canvas.save()
    ids = [MEMORY_VAT, "FR18000000002"] if multiple else [MEMORY_VAT]
    tax_registration = "".join(
        f'<ram:SpecifiedTaxRegistration><ram:ID schemeID="VA">{vat}</ram:ID>'
        "</ram:SpecifiedTaxRegistration>"
        for vat in ids
    )
    xml = FACTUR_X_INCOMPLETE.replace(
        b"</ram:SellerTradeParty>", tax_registration.encode() + b"</ram:SellerTradeParty>"
    )
    writer = pypdf.PdfWriter(clone_from=pypdf.PdfReader(out))
    writer.add_attachment("factur-x.xml", xml)
    pdf = io.BytesIO()
    writer.write(pdf)
    _drop(monde, "facture.pdf", pdf.getvalue(), org_unit)


@given(
    parsers.parse(
        'une Factur-X incomplète du fournisseur de démonstration déposée dans "{org_unit}"'
    )
)
def depot_memoire(monde: Monde, org_unit: str) -> None:
    if org_unit != UNIT:
        (monde.folders[UNIT] / "facture.pdf").unlink()
    _factur_x_memoire(monde, org_unit)


@given(parsers.parse('la mémoire ne peut pas être consultée car "{condition}"'))
def memoire_indisponible(monde: Monde, condition: str) -> None:
    if condition == "un fournisseur non confirmé sur le PDF":
        _factur_x_memoire(monde, UNIT, visible=False)
    elif condition == "un fournisseur XML ambigu":
        _factur_x_memoire(monde, UNIT, multiple=True)
    else:
        path = monde.pack_dir / "memoire-fournisseurs" / UNIT / "exemples.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{", encoding="utf-8")


@then("seul le repère approuvé de cette unité est transmis et sa référence est conservée")
def memoire_utilisee(monde: Monde, rejeu: Rejeu) -> None:
    [(_, prompt)] = rejeu.appels
    assert json.loads(prompt.data)["reperes_fournisseur"] == [
        {"champ": "total_tva", "zone": "totaux"}
    ]
    assert MEMORY_REF not in prompt.data
    assert _resultat(monde)["references_memoire_fournisseur"] == [MEMORY_REF]
    trace = [
        event
        for event in _events(monde)
        if event.action == "documents.extraction.memoire_fournisseur"
    ]
    [event] = trace
    assert event.org_unit == UNIT
    assert event.resource.endswith("/" + MEMORY_REF)
    assert MEMORY_VAT not in event.resource


@then("aucun exemple de mémoire n'accompagne l'extraction")
def sans_exemple(monde: Monde, rejeu: Rejeu) -> None:
    [(_, prompt)] = rejeu.appels
    assert "reperes_fournisseur" not in json.loads(prompt.data)
    memoire_non_utilisee(monde)


@then("aucune utilisation de la mémoire n'est enregistrée")
def memoire_non_utilisee(monde: Monde) -> None:
    assert "references_memoire_fournisseur" not in _resultat(monde)
    assert not any(
        event.action == "documents.extraction.memoire_fournisseur" for event in _events(monde)
    )

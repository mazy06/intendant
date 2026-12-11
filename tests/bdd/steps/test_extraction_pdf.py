"""Parcours S16 par la relève réelle, avec PDF, pack et passerelle réels."""

from __future__ import annotations

import io
import json
import subprocess
from decimal import Decimal
from typing import Any

import pypdf
import pytest
from PIL import Image, ImageDraw
from pytest_bdd import given, parsers, scenarios, then, when
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from intendant.bootstrap import ingestion as composition_ingestion
from intendant.bootstrap import services
from intendant.documents.infrastructure.extraction_ocr import TesseractOcr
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
    _edit(_overlay(monde, UNIT), "llm.sensitive_tasks", "claude-sonnet-5-5")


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
    assert data["revues"] == ["incoherence_pdf_xml"]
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

"""Charge des pièces fictives du pack Exemple Industries par la relève réelle."""

from __future__ import annotations

import argparse
import io
import os
import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pypdf
import pypdfium2 as pdfium
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from intendant.bootstrap import ingestion
from intendant.documents.application.extraction import ExtractDocument, ExtractionReply
from intendant.documents.application.ports import IngestionConfigSource
from intendant.documents.domain.document_type import DocumentType
from intendant.documents.domain.extraction import DEFAULT_EXTRACTION_CONTEXT, ExtractionContext
from intendant.documents.domain.ingestion import IngestionConfig, SourceConfig, SourceKind
from intendant.documents.infrastructure.sources import PackSourceReaders

FRANCE = "exemple-france/bu-services"
ALLEMAGNE = "exemple-deutschland/bu-equipements"
REFERENCE = re.compile(r"\bDEMO-[A-Z-]+(?:[0-9]+)?\b")
PAGINATION_PREFIX = "DEMO-PAGE-"
VALIDATIONS_PREFIX = "DEMO-VALIDATION-"
LARGEUR, HAUTEUR = 595, 842
FACTURE_UNIQUE = {"type": "facture", "piece_unique": True}
SOURCE = "demo-documents"


@dataclass(frozen=True)
class Facture:
    reference: str
    entreprise: str = "Hydraulique Michel SA"
    tva: str = "FR44990086803"
    iban: str = "FR7699949374413991045540284"
    ht: str = "100.00"
    taxe: str = "20.00"
    ttc: str = "120.00"
    score: float = 0.99

    def champs(self) -> dict[str, tuple[str, str]]:
        return {
            "numero": (self.reference, f"Facture {self.reference}"),
            "date": ("2026-03-01", "Date 01/03/2026"),
            "fournisseur_nom": (self.entreprise, self.entreprise),
            "fournisseur_tva": (self.tva, f"TVA fournisseur {self.tva}"),
            "fournisseur_iban": (self.iban, f"IBAN {self.iban}"),
            "devise": ("EUR", "Devise EUR"),
            "total_ht": (self.ht, f"Total HT {self.ht}"),
            "total_tva": (self.taxe, f"Montant TVA {self.taxe}"),
            "total_ttc": (self.ttc, f"Total TTC {self.ttc}"),
        }


def _factures(*, pagination: bool, pagination_validations: bool = False) -> dict[str, Facture]:
    if pagination_validations:
        factures = (
            Facture(f"{VALIDATIONS_PREFIX}{index:02d}", score=0.82) for index in range(1, 37)
        )
        return {facture.reference: facture for facture in factures}
    de = Facture(
        "DEMO-PLAFOND",
        "Bergmann Anlagen GmbH",
        "DE827446238",
        "DE74999446252340247605",
        "2000.00",
        "380.00",
        "2380.00",
    )
    exemples = (
        Facture("DEMO-AUTO"),
        Facture("DEMO-NOM-FOURNISSEUR", "Hydraulique Michel Services"),
        Facture("DEMO-CONFIANCE", score=0.82),
        Facture("DEMO-LOT-A", score=0.9),
        Facture("DEMO-LOT-B", ht="200.00", taxe="40.00", ttc="240.00"),
        Facture("DEMO-ECART", ttc="122.00"),
        Facture("DEMO-SCAN", score=0.86),
        Facture("DEMO-MEMOIRE", "Atelier de démonstration", "FR15000000001", score=0.89),
        de,
    )
    supplement = (
        Facture(f"{PAGINATION_PREFIX}{index:02d}") for index in range(1, 25) if pagination
    )
    return {facture.reference: facture for facture in (*exemples, *supplement)}


def _references(pages: tuple[str, ...]) -> Iterator[tuple[int, str]]:
    for number, page in enumerate(pages, 1):
        yield from ((number, match) for match in REFERENCE.findall(page))


@dataclass(frozen=True)
class RejeuDemo:
    """Seules les réponses du modèle sont rejouées. Les preuves restent à attester sur la pièce."""

    factures: dict[str, Facture]

    def classify(
        self, org_unit: str, pages: tuple[str, ...], types: tuple[DocumentType, ...]
    ) -> ExtractionReply:
        if org_unit not in (FRANCE, ALLEMAGNE) or not any(kind.name == "facture" for kind in types):
            return ExtractionReply(None, Decimal(0))
        refs = list(_references(pages))
        if [ref for _, ref in refs] == ["DEMO-LOT-A", "DEMO-LOT-B"]:
            plages = [
                {"debut": p, "fin": p, "type": "facture", "numero": ref, "ancre": f"Facture {ref}"}
                for p, ref in refs
            ]
            return ExtractionReply({"piece_unique": False, "plages": plages}, Decimal(0))
        payload = FACTURE_UNIQUE if len(refs) == 1 else {"piece_unique": False, "ambigu": True}
        return ExtractionReply(payload, Decimal(0))

    def extract(
        self,
        org_unit: str,
        pages: tuple[str, ...],
        document_type: DocumentType,
        *,
        context: ExtractionContext = DEFAULT_EXTRACTION_CONTEXT,
    ) -> ExtractionReply:
        references = [ref for _, ref in _references(pages)]
        if org_unit not in (FRANCE, ALLEMAGNE) or document_type.name != "facture":
            return ExtractionReply(None, Decimal(0))
        if len(references) != 1 or references[0] not in self.factures:
            return ExtractionReply(None, Decimal(0))
        facture = self.factures[references[0]]
        fields = {
            name: (value, label)
            for name, (value, label) in facture.champs().items()
            if name not in (context.known_fields or ())
        }
        return ExtractionReply(
            {
                "piece_unique": True,
                "champs": {name: value for name, (value, _) in fields.items()},
                "preuves": {
                    name: {
                        "confiance": facture.score if name == "total_ttc" else 0.99,
                        "citations": [{"page": context.first_page or 1, "texte": label}],
                    }
                    for name, (_, label) in fields.items()
                },
            },
            Decimal(0),
        )


def _pdf(factures: list[Facture], annotation: str, *, ambigu: bool = False) -> bytes:
    out = io.BytesIO()
    pdf = Canvas(out, pagesize=(LARGEUR, HAUTEUR), invariant=True)
    for index, facture in enumerate(factures):
        top = HAUTEUR - 60 - (index * 290 if ambigu else 0)
        pdf.setFillColor(colors.HexColor("#171c25"))
        pdf.setFont("Helvetica-Bold", 21)
        pdf.drawString(55, top, facture.champs()["numero"][1])
        pdf.setFont("Helvetica", 13)
        for line, (_, label) in enumerate(list(facture.champs().values())[1:]):
            pdf.drawString(55, top - 45 - line * 26, label)
        if not ambigu or index == len(factures) - 1:
            pdf.setFillColor(colors.HexColor("#444e5e"))
            pdf.setFont("Helvetica", 10)
            pdf.drawString(55, 60, f"Intendant | Démonstration | {annotation}")
            pdf.showPage()
    pdf.save()
    return out.getvalue()


def _scan(content: bytes) -> bytes:
    out = io.BytesIO()
    canvas = Canvas(out, pagesize=(LARGEUR, HAUTEUR), invariant=True)
    with pdfium.PdfDocument(content) as pdf:
        page = pdf[0]
        try:
            bitmap = page.render(scale=3)
            try:
                canvas.drawImage(ImageReader(bitmap.to_pil()), 0, 0, LARGEUR, HAUTEUR)
            finally:
                bitmap.close()
        finally:
            page.close()
    canvas.save()
    return out.getvalue()


def _memoire(facture: Facture) -> bytes:
    pdf = io.BytesIO(_pdf([facture], "Factur-X à compléter"))
    xml = f"""<rsm:CrossIndustryInvoice
 xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
 xmlns:ram="urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"
 xmlns:udt="urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100">
 <rsm:ExchangedDocument>
  <ram:ID>{facture.reference}</ram:ID><ram:TypeCode>380</ram:TypeCode>
  <ram:IssueDateTime><udt:DateTimeString format="102">20260301</udt:DateTimeString>
  </ram:IssueDateTime>
 </rsm:ExchangedDocument>
 <rsm:SupplyChainTradeTransaction>
  <ram:ApplicableHeaderTradeAgreement><ram:SellerTradeParty>
   <ram:Name>{facture.entreprise}</ram:Name>
   <ram:SpecifiedTaxRegistration><ram:ID schemeID="VA">{facture.tva}</ram:ID>
   </ram:SpecifiedTaxRegistration>
  </ram:SellerTradeParty></ram:ApplicableHeaderTradeAgreement>
  <ram:ApplicableHeaderTradeSettlement>
   <ram:InvoiceCurrencyCode>EUR</ram:InvoiceCurrencyCode>
   <ram:SpecifiedTradeSettlementHeaderMonetarySummation>
    <ram:TaxBasisTotalAmount>{facture.ht}</ram:TaxBasisTotalAmount>
    <ram:GrandTotalAmount>{facture.ttc}</ram:GrandTotalAmount>
   </ram:SpecifiedTradeSettlementHeaderMonetarySummation>
  </ram:ApplicableHeaderTradeSettlement>
 </rsm:SupplyChainTradeTransaction>
</rsm:CrossIndustryInvoice>"""
    writer = pypdf.PdfWriter(clone_from=pypdf.PdfReader(pdf))
    writer.add_attachment("factur-x.xml", xml.encode())
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _ubl() -> bytes:
    return b"""<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
 xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
 xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2">
 <cbc:ID>DEMO-IBAN</cbc:ID><cbc:IssueDate>2026-03-01</cbc:IssueDate>
 <cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>
 <cac:AccountingSupplierParty><cac:Party>
  <cac:PartyLegalEntity><cbc:RegistrationName>Hydraulique Michel SA</cbc:RegistrationName>
  </cac:PartyLegalEntity>
  <cac:PartyTaxScheme><cbc:CompanyID>FR44990086803</cbc:CompanyID></cac:PartyTaxScheme>
 </cac:Party></cac:AccountingSupplierParty>
 <cac:PaymentMeans><cac:PayeeFinancialAccount><cbc:ID>FR7699982982697594210872848</cbc:ID>
 </cac:PayeeFinancialAccount></cac:PaymentMeans>
 <cac:TaxTotal><cbc:TaxAmount>20.00</cbc:TaxAmount></cac:TaxTotal>
 <cac:LegalMonetaryTotal><cbc:TaxExclusiveAmount>100.00</cbc:TaxExclusiveAmount>
 <cbc:TaxInclusiveAmount>120.00</cbc:TaxInclusiveAmount></cac:LegalMonetaryTotal>
</Invoice>"""


@dataclass(frozen=True)
class ConfigurationDemo:
    config: IngestionConfigSource

    def for_unit(self, unit: str) -> IngestionConfig:
        source = SourceConfig(SOURCE, SourceKind.FOLDER, {"path": unit}, quota_per_hour=50)
        return replace(self.config.for_unit(unit), sources=(source,))


def _deposer(
    staging: Path, factures: dict[str, Facture], *, pagination_validations: bool = False
) -> None:
    france, allemagne = staging / FRANCE, staging / ALLEMAGNE
    france.mkdir(parents=True)
    if pagination_validations:
        for reference, facture in factures.items():
            (france / f"{reference}.pdf").write_bytes(_pdf([facture], "Total à relire"))
        return
    allemagne.mkdir(parents=True)
    auto, revue = factures["DEMO-AUTO"], factures["DEMO-CONFIANCE"]
    lot = [factures["DEMO-LOT-A"], factures["DEMO-LOT-B"]]
    documents = {
        "01-validation-automatique.pdf": _pdf([auto], "Premier dépôt"),
        "02-doublon-metier.pdf": _pdf([auto], "Deuxième dépôt avec un contenu distinct"),
        "03-validation-humaine.pdf": _pdf([revue], "Total à relire"),
        "04-controle-ecart.pdf": _pdf([factures["DEMO-ECART"]], "Écart entre les totaux"),
        "05-lot.pdf": _pdf(lot, "Lot de deux factures"),
        "06-lot-ambigu.pdf": _pdf(lot, "Deux factures sur la même page", ambigu=True),
        "07-scan.pdf": _scan(_pdf([factures["DEMO-SCAN"]], "Scan pour OCR")),
        "08-factur-x-memoire.pdf": _memoire(factures["DEMO-MEMOIRE"]),
        "09-facture-ubl-iban.xml": _ubl(),
        "10-nom-fournisseur.pdf": _pdf(
            [factures["DEMO-NOM-FOURNISSEUR"]], "Divergence de dénomination"
        ),
    }
    for name, content in documents.items():
        (france / name).write_bytes(content)
    for reference, facture in factures.items():
        if reference.startswith(PAGINATION_PREFIX):
            (france / f"{reference}.pdf").write_bytes(_pdf([facture], "Essai de pagination"))
    (allemagne / "09-plafond-unite.pdf").write_bytes(
        _pdf([factures["DEMO-PLAFOND"]], "Plafond local dépassé")
    )


def _charger(pack: Path, *, pagination: bool, pagination_validations: bool = False) -> None:
    if pack.name != "exemple-groupe" or not (pack / "annuaire-demo").is_dir():
        message = "Le chargement est réservé au pack exemple-groupe."
        raise ValueError(message)
    factures = _factures(pagination=pagination, pagination_validations=pagination_validations)
    env = dict(os.environ, INTENDANT_REDIS_URL="", INTENDANT_ACTOR="local:demo-documents")
    build_extraction = ingestion.build_document_extraction
    model = RejeuDemo(factures)

    def extraction(pack_dir: Path, environ: dict[str, str]) -> ExtractDocument:
        return replace(build_extraction(pack_dir, environ), model=model)

    with TemporaryDirectory(prefix="intendant-documents-demo-") as directory:
        staging = Path(directory)
        _deposer(staging, factures, pagination_validations=pagination_validations)
        with patch.object(ingestion, "build_document_extraction", extraction):
            services = ingestion.build_ingestion_services(pack, env)
            releve = replace(
                services.ingest,
                config=ConfigurationDemo(services.ingest.config),
                readers=PackSourceReaders(staging),
            )
            try:
                for unit in (FRANCE,) if pagination_validations else (FRANCE, ALLEMAGNE):
                    report = releve.execute(unit)
                    print(f"{unit} · {report.counts(SOURCE)}")
                    if report.errors:
                        message = f"Relève incomplète pour {unit} : {report.errors}"
                        raise RuntimeError(message)
            finally:
                services.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--pagination", action="store_true", help="Ajoute 24 factures numérotées.")
    modes.add_argument(
        "--pagination-validations",
        action="store_true",
        help="Charge 36 factures numérotées en attente de validation.",
    )
    args = parser.parse_args()
    _charger(
        args.pack.resolve(),
        pagination=args.pagination,
        pagination_validations=args.pagination_validations,
    )


if __name__ == "__main__":
    main()

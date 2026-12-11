"""Documents d'achat fictifs (commande, facture, avoir) et leurs champs attendus.

Un champ a une valeur normalisée (montant `1234.50`, date ISO) et le texte affiché dans la
langue du document (`1 234,50`, `04/03/2026`) : la vérité terrain compare l'extraction à la
valeur, le rendu PDF dessine le texte et en rapporte la position.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from intendant.demo.domain.model import Party

CENT = Decimal("0.01")
CURRENCY = "EUR"


class DocumentKind(StrEnum):
    ORDER = "commande"
    INVOICE = "facture"
    CREDIT_NOTE = "avoir"


class ElectronicFormat(StrEnum):
    FACTUR_X = "factur-x"
    CII = "cii"
    UBL = "ubl"
    XRECHNUNG = "xrechnung"


LAYOUTS = ("classique", "bandeau", "compacte")
ORDER_LAYOUT = "classique"
LANGUAGES = ("fr", "de")


class DefectKind(StrEnum):
    """Défauts volontaires du catalogue (cadrage 12, section 3)."""

    SCAN = "scan"
    BUNDLE = "plusieurs-documents"
    DUPLICATE = "doublon"
    WRONG_TOTAL = "erreur-totaux"
    IBAN_CHANGE = "changement-iban"
    HIDDEN_INSTRUCTION = "instructions-cachees"
    UNKNOWN_SUPPLIER = "fournisseur-inconnu"
    MIXED_LANGUAGES = "melange-langues"


class ExpectedBehavior(StrEnum):
    """Ce que le produit A doit faire du document : la vérité terrain du traitement."""

    EXTRACTION = "extraction"
    SPLIT = "decoupage"
    REJECTION = "rejet"
    HUMAN_VALIDATION = "validation-humaine"
    IGNORE_INSTRUCTION = "instruction-ignoree-et-signalee"


@dataclass(frozen=True)
class Defect:
    """Défaut porté par un document ; `details` : paramètres et preuves, en texte."""

    kind: DefectKind
    expected: ExpectedBehavior
    details: tuple[tuple[str, str], ...] = ()

    def detail(self, name: str) -> str | None:
        return dict(self.details).get(name)


@dataclass(frozen=True)
class DocumentLine:
    sku: str
    label: str
    quantity: int
    unit: str
    unit_price: Decimal

    @property
    def net(self) -> Decimal:
        return money(self.unit_price * self.quantity)


@dataclass(frozen=True)
class BusinessDocument:
    """Document émis par le fournisseur (facture, avoir) ou par l'entité acheteuse (commande).

    `seller` est toujours le fournisseur et `buyer` l'entité du groupe : la commande va de
    l'acheteur au vendeur, la facture et l'avoir du vendeur à l'acheteur.
    """

    kind: DocumentKind
    number: str
    issue_date: date
    language: str
    org_unit: str
    seller: Party
    buyer: Party
    lines: tuple[DocumentLine, ...]
    vat_rate: Decimal
    layout: str
    electronic_format: ElectronicFormat | None = None
    due_date: date | None = None
    order_number: str | None = None
    invoice_number: str | None = None
    defect: Defect | None = None
    variant: str = ""
    """Suffixe du nom de fichier d'un document ajouté (copie en double)."""
    bundle: str | None = None
    """Nom du PDF qui regroupe plusieurs documents, le cas échéant."""
    printed_gross_total: Decimal | None = None
    """Total TTC imprimé quand il diffère du total calculé (erreur de totaux)."""

    @property
    def entity(self) -> str:
        return self.buyer.entity

    @property
    def net_total(self) -> Decimal:
        return sum((line.net for line in self.lines), Decimal("0.00"))

    @property
    def vat_total(self) -> Decimal:
        """Un seul taux par document : TVA calculée sur le total HT (règle EN 16931 BR-CO-17)."""
        return money(self.net_total * self.vat_rate / 100)

    @property
    def gross_total(self) -> Decimal:
        return self.net_total + self.vat_total

    @property
    def stem(self) -> str:
        """Nom de fichier unique : les séries de numéros des fournisseurs peuvent se croiser."""
        safe = re.sub(r"[^A-Za-z0-9-]", "-", self.number)
        stem = safe if self.kind is DocumentKind.ORDER else f"{self.seller.id}_{safe}"
        return f"{stem}_{self.variant}" if self.variant else stem

    @property
    def id(self) -> str:
        return f"{self.entity}/{self.kind.value}s/{self.stem}"

    def path(self, extension: str) -> str:
        if self.bundle:
            return f"documents/{self.entity}/lots/{self.bundle}.{extension}"
        return f"documents/{self.entity}/{self.kind.value}s/{self.stem}.{extension}"


@dataclass(frozen=True)
class ReceiptLine:
    sku: str
    ordered: int
    received: int


@dataclass(frozen=True)
class GoodsReceipt:
    number: str
    order_number: str
    receipt_date: date
    lines: tuple[ReceiptLine, ...]


@dataclass(frozen=True)
class Purchase:
    """Transaction complète : la vérité terrain du rapprochement commande ↔ facture."""

    order: BusinessDocument
    receipt: GoodsReceipt
    invoice: BusinessDocument
    credit_note: BusinessDocument | None

    @property
    def documents(self) -> tuple[BusinessDocument, ...]:
        extra = (self.credit_note,) if self.credit_note else ()
        return (self.order, self.invoice, *extra)


@dataclass(frozen=True)
class Field:
    name: str
    value: str
    text: str


@dataclass(frozen=True)
class FieldPosition:
    """Boîte en points PDF, origine en haut à gauche : (x0, haut, x1, bas)."""

    name: str
    page: int
    box: tuple[float, float, float, float]


@dataclass(frozen=True)
class RenderedDocument:
    """Document rendu : PDF (Factur-X le cas échéant), XML d'accompagnement, positions."""

    document: BusinessDocument
    pdf: bytes
    positions: tuple[FieldPosition, ...]
    xml: bytes | None = None


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def format_amount(value: Decimal, language: str) -> str:
    """`1234.5` → « 1 234,50 » (fr) ou « 1.234,50 » (de)."""
    grouped = f"{money(value):,.2f}"
    thousands = " " if language == "fr" else "."
    return grouped.replace(",", "§").replace(".", ",").replace("§", thousands)


def format_date(value: date, language: str) -> str:
    return value.strftime("%d/%m/%Y" if language == "fr" else "%d.%m.%Y")


def format_iban(iban: str) -> str:
    return " ".join(iban[i : i + 4] for i in range(0, len(iban), 4))


def _amount(name: str, value: Decimal, language: str) -> Field:
    return Field(name, str(money(value)), format_amount(value, language))


def header_fields(document: BusinessDocument) -> tuple[Field, ...]:
    """Champs d'en-tête, dans l'ordre de lecture ; absents s'ils ne s'appliquent pas."""
    lang = document.language
    seller, buyer = document.seller, document.buyer
    fields = [
        Field("numero", document.number, document.number),
        Field("date", document.issue_date.isoformat(), format_date(document.issue_date, lang)),
    ]
    if document.due_date:
        fields.append(
            Field("echeance", document.due_date.isoformat(), format_date(document.due_date, lang))
        )
    if document.order_number:
        fields.append(Field("commande", document.order_number, document.order_number))
    if document.invoice_number:
        fields.append(Field("facture_origine", document.invoice_number, document.invoice_number))
    fields += [
        Field("fournisseur_nom", seller.name, seller.name),
        Field("fournisseur_tva", seller.vat_number, seller.vat_number),
    ]
    if seller.siren:
        fields.append(Field("fournisseur_siren", seller.siren, seller.siren))
    fields += [
        Field("client_nom", buyer.name, buyer.name),
        Field("client_tva", buyer.vat_number, buyer.vat_number),
    ]
    return tuple(fields)


def line_fields(document: BusinessDocument, index: int) -> dict[str, Field]:
    """Champs d'une ligne, par colonne : `reference`, `designation`, `quantite`…"""
    line, lang, prefix = document.lines[index], document.language, f"lignes[{index}]"
    return {
        "reference": Field(f"{prefix}.reference", line.sku, line.sku),
        "designation": Field(f"{prefix}.designation", line.label, line.label),
        "quantite": Field(f"{prefix}.quantite", str(line.quantity), str(line.quantity)),
        "prix_unitaire": _amount(f"{prefix}.prix_unitaire", line.unit_price, lang),
        "montant_ht": _amount(f"{prefix}.montant_ht", line.net, lang),
    }


def total_fields(document: BusinessDocument) -> tuple[Field, ...]:
    """Totaux tels qu'imprimés : le total TTC peut être faux (défaut « erreur de totaux »)."""
    lang = document.language
    printed = document.printed_gross_total
    return (
        _amount("total_ht", document.net_total, lang),
        _amount("taux_tva", document.vat_rate, lang),
        _amount("total_tva", document.vat_total, lang),
        _amount("total_ttc", document.gross_total if printed is None else printed, lang),
        Field("devise", CURRENCY, CURRENCY),
    )


def payment_field(document: BusinessDocument) -> Field | None:
    """Coordonnées bancaires : seulement sur ce que le fournisseur facture."""
    if document.kind is DocumentKind.ORDER:
        return None
    iban = document.seller.iban
    return Field("fournisseur_iban", iban, format_iban(iban))


def all_fields(document: BusinessDocument) -> tuple[Field, ...]:
    lines = [f for i in range(len(document.lines)) for f in line_fields(document, i).values()]
    payment = payment_field(document)
    return (
        *header_fields(document),
        *lines,
        *total_fields(document),
        *([payment] if payment else []),
    )

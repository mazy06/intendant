"""Rendu PDF des documents d'achat avec la position de chaque champ (ReportLab).

Chaque champ est dessiné par un seul appel de texte et sa boîte est calculée avec les
métriques de la police : la vérité terrain est exacte par construction. Trois mises en page
génériques (position des blocs, ordre des colonnes, police) ; aucune n'imite un éditeur.
Sortie invariante (`invariant=True`) : ni date de création ni identifiant aléatoire.
Complexité : O(lignes).
"""

from __future__ import annotations

import io
from dataclasses import dataclass

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import getAscentDescent, stringWidth
from reportlab.pdfgen.canvas import Canvas

from morphic.demo.domain.documents import (
    BusinessDocument,
    DocumentKind,
    Field,
    FieldPosition,
    header_fields,
    line_fields,
    payment_field,
    total_fields,
)

PAGE_WIDTH, PAGE_HEIGHT = A4
_MARGIN = 50.0
_RIGHT = PAGE_WIDTH - _MARGIN
_PARTY_TOP = 55.0
_TITLE_TOP = 185.0
_REFERENCES_TOP = 215.0
_TABLE_TOP = 320.0
_NEXT_PAGE_TOP = 60.0
_BOTTOM = PAGE_HEIGHT - 70.0
_TOTALS_ROWS = 7

_COLUMN_WIDTHS = {
    "reference": 62.0,
    "designation": 205.0,
    "quantite": 45.0,
    "prix_unitaire": 92.0,
    "montant_ht": 91.0,
}
_NUMERIC = frozenset({"quantite", "prix_unitaire", "montant_ht"})


@dataclass(frozen=True)
class _Style:
    font: str
    bold: str
    size: float
    seller_on_left: bool
    columns: tuple[str, ...]
    totals_on_left: bool
    band: bool

    @property
    def row(self) -> float:
        return self.size * 1.7


_STYLES = {
    "classique": _Style(
        "Helvetica",
        "Helvetica-Bold",
        9.0,
        seller_on_left=True,
        columns=("reference", "designation", "quantite", "prix_unitaire", "montant_ht"),
        totals_on_left=False,
        band=False,
    ),
    "bandeau": _Style(
        "Helvetica",
        "Helvetica-Bold",
        9.5,
        seller_on_left=False,
        columns=("designation", "reference", "quantite", "prix_unitaire", "montant_ht"),
        totals_on_left=False,
        band=True,
    ),
    "compacte": _Style(
        "Times-Roman",
        "Times-Bold",
        8.5,
        seller_on_left=True,
        columns=("designation", "quantite", "prix_unitaire", "montant_ht", "reference"),
        totals_on_left=True,
        band=False,
    ),
}

_TITLES = {
    "fr": {
        DocumentKind.ORDER: "BON DE COMMANDE",
        DocumentKind.INVOICE: "FACTURE",
        DocumentKind.CREDIT_NOTE: "AVOIR",
    },
    "de": {
        DocumentKind.ORDER: "BESTELLUNG",
        DocumentKind.INVOICE: "RECHNUNG",
        DocumentKind.CREDIT_NOTE: "GUTSCHRIFT",
    },
}
_LABELS = {
    "fr": {
        "numero": "N°",
        "date": "Date",
        "echeance": "Échéance",
        "commande": "Votre commande",
        "facture_origine": "Facture d'origine",
        "tva": "N° TVA",
        "siren": "SIREN",
        "client": "Client",
        "fournisseur": "Fournisseur",
        "reference": "Référence",
        "designation": "Désignation",
        "quantite": "Qté",
        "prix_unitaire": "Prix unitaire HT",
        "montant_ht": "Montant HT",
        "total_ht": "Total HT",
        "taux_tva": "Taux TVA (%)",
        "total_tva": "Montant TVA",
        "total_ttc": "Total TTC",
        "devise": "Devise",
        "fournisseur_iban": "IBAN",
        "page": "Page",
    },
    "de": {
        "numero": "Nr.",
        "date": "Datum",
        "echeance": "Fällig am",
        "commande": "Ihre Bestellung",
        "facture_origine": "Ursprungsrechnung",
        "tva": "USt-IdNr.",
        "siren": "SIREN",
        "client": "Kunde",
        "fournisseur": "Lieferant",
        "reference": "Art.-Nr.",
        "designation": "Bezeichnung",
        "quantite": "Menge",
        "prix_unitaire": "Einzelpreis netto",
        "montant_ht": "Betrag netto",
        "total_ht": "Summe netto",
        "taux_tva": "USt-Satz (%)",
        "total_tva": "USt-Betrag",
        "total_ttc": "Gesamtbetrag",
        "devise": "Währung",
        "fournisseur_iban": "IBAN",
        "page": "Seite",
    },
}


def render_pdf(document: BusinessDocument) -> tuple[bytes, tuple[FieldPosition, ...]]:
    """PDF du document et position de chacun de ses champs attendus."""
    page = _Page(_STYLES[document.layout], _LABELS[document.language])
    _header(page, document)
    top = _lines(page, document)
    _totals(page, document, top)
    return page.finish(), tuple(page.positions)


class _Page:
    """Canevas en coordonnées haut-gauche qui note la boîte de chaque champ dessiné."""

    def __init__(self, style: _Style, labels: dict[str, str]) -> None:
        self._buffer = io.BytesIO()
        self._canvas = Canvas(self._buffer, pagesize=A4, invariant=True)
        self.style = style
        self.labels = labels
        self.number = 1
        self.positions: list[FieldPosition] = []
        self._decorate()

    def text(  # noqa: PLR0913 - texte positionné : chaque option de rendu est indépendante
        self,
        text: str,
        x: float,
        top: float,
        *,
        field: Field | None = None,
        bold: bool = False,
        size: float | None = None,
        right: bool = False,
    ) -> float:
        """Dessine `text` (aligné à droite sur `x` si `right`) ; renvoie son bord droit."""
        font = self.style.bold if bold else self.style.font
        size = size or self.style.size
        ascent, descent = getAscentDescent(font, size)
        width = float(stringWidth(text, font, size))
        x0 = x - width if right else x
        baseline = top + ascent
        self._canvas.setFont(font, size)
        self._canvas.drawString(x0, PAGE_HEIGHT - baseline, text)
        if field is not None:
            box = (round(x0, 2), round(top, 2), round(x0 + width, 2), round(baseline - descent, 2))
            self.positions.append(FieldPosition(field.name, self.number, box))
        return x0 + width

    def labelled(self, label: str, field: Field, x: float, top: float) -> None:
        end = self.text(f"{label} :", x, top)
        self.text(field.text, end + 4, top, field=field)

    def new_page(self) -> float:
        self._footer()
        self._canvas.showPage()
        self.number += 1
        self._decorate()
        return _NEXT_PAGE_TOP

    def finish(self) -> bytes:
        self._footer()
        self._canvas.save()
        return self._buffer.getvalue()

    def _decorate(self) -> None:
        if self.style.band:
            self._canvas.setFillGray(0.88)
            self._canvas.rect(0, PAGE_HEIGHT - 38, PAGE_WIDTH, 38, stroke=0, fill=1)
            self._canvas.setFillGray(0)

    def _footer(self) -> None:
        self.text(f"{self.labels['page']} {self.number}", _RIGHT, _BOTTOM + 40, right=True)


def _header(page: _Page, document: BusinessDocument) -> None:
    style, labels = page.style, page.labels
    issuer_x, addressee_x = (_MARGIN, 330.0) if style.seller_on_left else (330.0, _MARGIN)
    # La commande est émise par l'acheteur : son bloc prend la place de l'émetteur.
    ordered = document.kind is DocumentKind.ORDER
    issuer, addressee = ("client", "fournisseur") if ordered else ("fournisseur", "client")
    _party(page, document, issuer, issuer_x, title=None)
    _party(page, document, addressee, addressee_x, title=labels[addressee])
    page.text(_TITLES[document.language][document.kind], _MARGIN, _TITLE_TOP, bold=True, size=16)
    fields = {f.name: f for f in header_fields(document)}
    top = _REFERENCES_TOP
    for name in ("numero", "date", "echeance", "commande", "facture_origine"):
        if name in fields:
            page.labelled(labels[name], fields[name], _MARGIN, top)
            top += style.row


def _party(
    page: _Page, document: BusinessDocument, role: str, x: float, *, title: str | None
) -> None:
    """Bloc d'adresse du fournisseur ou du client : nom, adresse et identifiants fiscaux."""
    party = document.seller if role == "fournisseur" else document.buyer
    fields = {f.name: f for f in header_fields(document)}
    top, step = _PARTY_TOP, page.style.row
    if title:
        page.text(title, x, top, bold=True)
        top += step
    page.text(fields[f"{role}_nom"].text, x, top, field=fields[f"{role}_nom"], bold=True)
    for line in (party.street, f"{party.postal_code} {party.city}"):
        top += step
        page.text(line, x, top)
    for suffix in ("tva", "siren"):
        name = f"{role}_{suffix}"
        if name in fields:
            top += step
            page.labelled(page.labels[suffix], fields[name], x, top)


def _column_edges(style: _Style) -> dict[str, tuple[float, float]]:
    edges, x = {}, _MARGIN
    for column in style.columns:
        edges[column] = (x, x + _COLUMN_WIDTHS[column])
        x += _COLUMN_WIDTHS[column]
    return edges


def _table_header(page: _Page, edges: dict[str, tuple[float, float]], top: float) -> float:
    for column, (left, right) in edges.items():
        label = page.labels[column]
        if column in _NUMERIC:
            page.text(label, right - 4, top, bold=True, right=True)
        else:
            page.text(label, left + 2, top, bold=True)
    return top + page.style.row * 1.3


def _lines(page: _Page, document: BusinessDocument) -> float:
    """Tableau des lignes, avec saut de page ; renvoie le haut de la zone suivante."""
    edges = _column_edges(page.style)
    top = _table_header(page, edges, _TABLE_TOP)
    for index in range(len(document.lines)):
        if top + page.style.row > _BOTTOM:
            top = _table_header(page, edges, page.new_page())
        fields = line_fields(document, index)
        for column, (left, right) in edges.items():
            if column in _NUMERIC:
                page.text(fields[column].text, right - 4, top, field=fields[column], right=True)
            else:
                page.text(fields[column].text, left + 2, top, field=fields[column])
        top += page.style.row
    return top + page.style.row


def _totals(page: _Page, document: BusinessDocument, top: float) -> None:
    row = page.style.row
    if top + row * _TOTALS_ROWS > _BOTTOM:
        top = page.new_page()
    label_x, value_x = (_MARGIN, _MARGIN + 230) if page.style.totals_on_left else (345.0, _RIGHT)
    for field in total_fields(document):
        bold = field.name == "total_ttc"
        page.text(page.labels[field.name], label_x, top, bold=bold)
        page.text(field.text, value_x, top, field=field, bold=bold, right=True)
        top += row
    payment = payment_field(document)
    if payment:
        page.labelled(page.labels[payment.name], payment, _MARGIN, top + row)

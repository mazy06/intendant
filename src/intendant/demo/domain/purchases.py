"""Achats fictifs : commande, réception, facture et parfois avoir, liés entre eux.

Chaque fournisseur a un style constant (mise en page, format électronique, série de
numéros) tiré une fois : c'est ce qui permet d'évaluer l'extraction par fournisseur.
Complexité : O(achats · lignes).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal

from intendant.demo.domain.documents import (
    LAYOUTS,
    ORDER_LAYOUT,
    BusinessDocument,
    DocumentKind,
    DocumentLine,
    ElectronicFormat,
    GoodsReceipt,
    Purchase,
    ReceiptLine,
)
from intendant.demo.domain.model import Party, Product
from intendant.demo.domain.profiles import EntitySpec, Profile

YEAR = 2026
_FIRST_ORDER = date(YEAR, 1, 5)
_ORDER_SPAN_DAYS = 290
_VAT_RATE = {"FR": Decimal("20.00"), "DE": Decimal("19.00")}
_LANGUAGE = {"FR": "fr", "DE": "de"}
_PAYMENT_DAYS = {"FR": (30, 45), "DE": (14, 30)}
_ORDER_PREFIX = {"FR": ("BC", "BR"), "DE": ("BE", "WE")}
_CREDIT_PREFIX = {"FR": "AV", "DE": "GS"}
# Format électronique d'un fournisseur ; `None` : PDF seul. Poids en pour cent.
_FORMATS: dict[str, tuple[tuple[ElectronicFormat | None, int], ...]] = {
    "FR": ((None, 40), (ElectronicFormat.FACTUR_X, 35), (ElectronicFormat.CII, 25)),
    "DE": ((None, 40), (ElectronicFormat.UBL, 30), (ElectronicFormat.XRECHNUNG, 30)),
}
_INVOICE_PATTERNS = {
    "FR": ("FA{year}-{n:04d}", "F-{n:06d}", "{year}/{n:05d}", "FAC-{year}-{n:04d}"),
    "DE": ("RE-{year}-{n:04d}", "R{year}{n:05d}", "{year}-{n:05d}", "RG-{n:06d}"),
}
PARTIAL_RECEIPT_PERCENT = 12
CREDIT_NOTE_PERCENT = 10


@dataclass
class _SupplierStyle:
    layout: str
    electronic_format: ElectronicFormat | None
    invoice_pattern: str
    next_invoice: int
    next_credit_note: int


def generate_purchases(
    profile: Profile,
    buyers: tuple[Party, ...],
    suppliers: tuple[Party, ...],
    products: tuple[Product, ...],
    rng: random.Random,
) -> tuple[Purchase, ...]:
    styles = {s.id: _style(s.country, rng) for s in suppliers}
    purchases: list[Purchase] = []
    for entity in profile.entities:
        builder = _PurchaseBuilder(
            entity=entity,
            buyer=next(b for b in buyers if b.entity == entity.path),
            org_units=profile.org_units_of(entity) or (entity.path,),
            products=products,
            rng=rng,
        )
        entity_suppliers = [s for s in suppliers if s.entity == entity.path]
        dates = sorted(_order_date(rng) for _ in range(entity.purchases))
        for number, order_date in enumerate(dates, start=1):
            supplier = rng.choice(entity_suppliers)
            purchases.append(builder.build(number, order_date, supplier, styles[supplier.id]))
    return tuple(purchases)


def _style(country: str, rng: random.Random) -> _SupplierStyle:
    formats, weights = zip(*_FORMATS[country], strict=True)
    return _SupplierStyle(
        layout=rng.choice(LAYOUTS),
        electronic_format=rng.choices(formats, weights)[0],
        invoice_pattern=rng.choice(_INVOICE_PATTERNS[country]),
        next_invoice=rng.randint(1, 900),
        next_credit_note=rng.randint(1, 90),
    )


def _order_date(rng: random.Random) -> date:
    return _FIRST_ORDER + timedelta(days=rng.randint(0, _ORDER_SPAN_DAYS))


@dataclass(frozen=True)
class _PurchaseBuilder:
    entity: EntitySpec
    buyer: Party
    org_units: tuple[str, ...]
    products: tuple[Product, ...]
    rng: random.Random

    def build(
        self, number: int, order_date: date, supplier: Party, style: _SupplierStyle
    ) -> Purchase:
        country, rng = self.entity.country, self.rng
        order_prefix, receipt_prefix = _ORDER_PREFIX[country]
        order = BusinessDocument(
            kind=DocumentKind.ORDER,
            number=f"{order_prefix}-{country}-{YEAR}-{number:05d}",
            issue_date=order_date,
            language=_LANGUAGE[country],
            org_unit=rng.choice(self.org_units),
            seller=supplier,
            buyer=self.buyer,
            lines=_order_lines(self.products, _LANGUAGE[country], rng),
            vat_rate=_VAT_RATE[country],
            layout=ORDER_LAYOUT,
        )
        receipt = _receipt(f"{receipt_prefix}-{country}-{YEAR}-{number:05d}", order, rng)
        invoice_date = receipt.receipt_date + timedelta(days=rng.randint(0, 6))
        invoice = replace(
            order,
            kind=DocumentKind.INVOICE,
            number=style.invoice_pattern.format(year=YEAR, n=style.next_invoice),
            issue_date=invoice_date,
            lines=tuple(
                replace(line, quantity=received.received)
                for line, received in zip(order.lines, receipt.lines, strict=True)
            ),
            layout=style.layout,
            electronic_format=style.electronic_format,
            due_date=invoice_date + timedelta(days=rng.choice(_PAYMENT_DAYS[country])),
            order_number=order.number,
        )
        style.next_invoice += 1
        credit_note = None
        if rng.randrange(100) < CREDIT_NOTE_PERCENT:
            credit_note = self._credit_note(invoice, style)
        return Purchase(order, receipt, invoice, credit_note)

    def _credit_note(self, invoice: BusinessDocument, style: _SupplierStyle) -> BusinessDocument:
        """Retour d'une partie d'une ligne : montants positifs, référence de la facture."""
        rng = self.rng
        returned = rng.choice(invoice.lines)
        credit_date = invoice.issue_date + timedelta(days=rng.randint(5, 20))
        style.next_credit_note += 1
        return replace(
            invoice,
            kind=DocumentKind.CREDIT_NOTE,
            number=f"{_CREDIT_PREFIX[self.entity.country]}-{YEAR}-{style.next_credit_note - 1:04d}",
            issue_date=credit_date,
            lines=(replace(returned, quantity=rng.randint(1, returned.quantity)),),
            due_date=credit_date,
            invoice_number=invoice.number,
        )


def _line_count(rng: random.Random) -> int:
    """Surtout des factures courtes, quelques-unes sur deux pages."""
    roll = rng.randrange(100)
    if roll < 85:  # noqa: PLR2004 - 85 % de factures courtes
        return rng.randint(1, 6)
    if roll < 95:  # noqa: PLR2004 - 10 % de factures moyennes
        return rng.randint(7, 15)
    return rng.randint(24, 32)


def _order_lines(
    products: tuple[Product, ...], language: str, rng: random.Random
) -> tuple[DocumentLine, ...]:
    chosen = rng.sample(products, min(_line_count(rng), len(products)))
    return tuple(
        DocumentLine(
            sku=p.sku,
            label=p.label_fr if language == "fr" else p.label_de,
            quantity=rng.randint(1, _max_quantity(p)),
            unit=p.unit,
            unit_price=Decimal(p.unit_price),
        )
        for p in chosen
    )


def _max_quantity(product: Product) -> int:
    """Quantités plausibles : peu d'articles chers, beaucoup de consommables."""
    price = Decimal(product.unit_price)
    if price > 500:  # noqa: PLR2004 - seuil d'article cher, en euros
        return 4
    if price > 100:  # noqa: PLR2004 - seuil d'article moyen, en euros
        return 15
    return 200 if product.unit in ("L", "KG") else 40


def _receipt(number: str, order: BusinessDocument, rng: random.Random) -> GoodsReceipt:
    lines = [ReceiptLine(line.sku, line.quantity, line.quantity) for line in order.lines]
    short = [i for i, line in enumerate(lines) if line.ordered > 1]
    if short and rng.randrange(100) < PARTIAL_RECEIPT_PERCENT:
        index = rng.choice(short)
        line = lines[index]
        lines[index] = ReceiptLine(line.sku, line.ordered, rng.randint(1, line.ordered - 1))
    return GoodsReceipt(
        number=number,
        order_number=order.number,
        receipt_date=order.issue_date + timedelta(days=rng.randint(2, 15)),
        lines=tuple(lines),
    )

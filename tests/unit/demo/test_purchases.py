"""Achats générés : liens, réceptions partielles, avoirs, styles constants par fournisseur."""

from __future__ import annotations

from collections import Counter, defaultdict

import pytest

from intendant.demo.domain.documents import (
    LAYOUTS,
    BusinessDocument,
    DocumentKind,
    ElectronicFormat,
)
from intendant.demo.domain.generator import generate
from intendant.demo.domain.model import DemoDataset
from intendant.demo.domain.profiles import profile

pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def dataset() -> DemoDataset:
    return generate(profile("eti-standard"), seed=42)


def _documents(dataset: DemoDataset) -> list[BusinessDocument]:
    return [d for p in dataset.purchases for d in p.documents]


def test_about_600_documents_60_percent_french(dataset: DemoDataset) -> None:
    documents = _documents(dataset)
    french = sum(d.language == "fr" for d in documents)
    assert 550 <= len(documents) <= 650
    assert 0.55 <= french / len(documents) <= 0.70


def test_purchases_link_order_receipt_invoice_and_credit_note(dataset: DemoDataset) -> None:
    for purchase in dataset.purchases:
        order, receipt, invoice = purchase.order, purchase.receipt, purchase.invoice
        assert receipt.order_number == invoice.order_number == order.number
        assert order.issue_date < receipt.receipt_date <= invoice.issue_date
        assert invoice.seller == order.seller
        assert invoice.org_unit == order.org_unit
        assert [line.quantity for line in invoice.lines] == [r.received for r in receipt.lines]
        if purchase.credit_note:
            credit = purchase.credit_note
            assert credit.invoice_number == invoice.number
            assert credit.seller == invoice.seller
            assert credit.issue_date > invoice.issue_date
            assert credit.gross_total <= invoice.gross_total


def test_some_receipts_are_partial_and_some_invoices_have_credit_notes(
    dataset: DemoDataset,
) -> None:
    partial = sum(any(r.received < r.ordered for r in p.receipt.lines) for p in dataset.purchases)
    credited = sum(p.credit_note is not None for p in dataset.purchases)
    assert 15 <= partial <= 60
    assert 15 <= credited <= 50


def test_a_supplier_keeps_its_layout_format_and_numbering(dataset: DemoDataset) -> None:
    styles: dict[str, set[tuple[str, object]]] = defaultdict(set)
    numbers: dict[str, list[str]] = defaultdict(list)
    for document in _documents(dataset):
        if document.kind is DocumentKind.ORDER:
            continue
        styles[document.seller.id].add((document.layout, document.electronic_format))
        numbers[document.seller.id].append(document.number)
    assert all(len(style) == 1 for style in styles.values())
    assert all(len(set(n)) == len(n) for n in numbers.values())


def test_formats_follow_the_country(dataset: DemoDataset) -> None:
    formats = Counter(
        (d.language, d.electronic_format)
        for d in _documents(dataset)
        if d.kind is DocumentKind.INVOICE
    )
    assert {f for (lang, f) in formats if lang == "fr"} == {
        None,
        ElectronicFormat.FACTUR_X,
        ElectronicFormat.CII,
    }
    assert {f for (lang, f) in formats if lang == "de"} == {
        None,
        ElectronicFormat.UBL,
        ElectronicFormat.XRECHNUNG,
    }


def test_each_language_uses_every_layout_and_orders_are_from_the_org_units(
    dataset: DemoDataset,
) -> None:
    documents = _documents(dataset)
    for language in ("fr", "de"):
        used = {d.layout for d in documents if d.language == language and d.kind != "commande"}
        assert used == set(LAYOUTS)
    units = {d.org_unit for d in documents}
    assert units == {
        "exemple-france/bu-equipements",
        "exemple-france/bu-services",
        "exemple-france/bu-services/comptabilite",
        "exemple-deutschland/bu-equipements",
    }


def test_some_invoices_are_long_enough_for_two_pages(dataset: DemoDataset) -> None:
    assert max(len(p.invoice.lines) for p in dataset.purchases) >= 24


def test_document_files_are_unique(dataset: DemoDataset) -> None:
    paths = [d.path("pdf") for d in _documents(dataset)]
    assert len(paths) == len(set(paths))


def test_small_company_profile_buys_from_its_single_unit() -> None:
    small = generate(profile("petite-pme"), seed=42)
    assert len(small.purchases) == 20
    assert {p.order.org_unit for p in small.purchases} == {"exemple-pme"}
    assert [b.name for b in small.buyers] == ["Exemple PME SARL"]

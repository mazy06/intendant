"""Adaptateur de rendu : PDF positionné, Factur-X reproductible, formats électroniques."""

from __future__ import annotations

import io
from dataclasses import replace

import pytest
from facturx import get_xml_from_pdf
from lxml import etree
from pypdf import PdfReader

from intendant.demo.domain.defect_rates import NO_DEFECTS
from intendant.demo.domain.documents import (
    LAYOUTS,
    BusinessDocument,
    DocumentKind,
    ElectronicFormat,
    all_fields,
)
from intendant.demo.domain.generator import generate
from intendant.demo.domain.profiles import profile
from intendant.demo.infrastructure.einvoice import XRECHNUNG_ID, electronic_xml
from intendant.demo.infrastructure.pdf import PAGE_HEIGHT, PAGE_WIDTH, render_pdf
from intendant.demo.infrastructure.rendering import PdfDocumentRenderer

pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def invoices() -> list[BusinessDocument]:
    dataset = generate(profile("eti-standard"), seed=42, defects=NO_DEFECTS)
    return [p.invoice for p in dataset.purchases]


def _invoice(invoices: list[BusinessDocument], language: str) -> BusinessDocument:
    return next(i for i in invoices if i.language == language)


@pytest.mark.parametrize("layout", LAYOUTS)
def test_every_field_is_positioned_once_inside_the_page(
    invoices: list[BusinessDocument], layout: str
) -> None:
    document = replace(_invoice(invoices, "fr"), layout=layout)
    _pdf, (positions,) = render_pdf([document])
    assert sorted(p.name for p in positions) == sorted(f.name for f in all_fields(document))
    for position in positions:
        x0, top, x1, bottom = position.box
        assert 0 <= x0 < x1 <= PAGE_WIDTH
        assert 0 <= top < bottom <= PAGE_HEIGHT


def test_long_invoice_continues_on_a_second_page(invoices: list[BusinessDocument]) -> None:
    longest = max(invoices, key=lambda i: len(i.lines))
    pdf, (positions,) = render_pdf([longest])
    pages = len(PdfReader(io.BytesIO(pdf)).pages)
    assert pages >= 2
    assert {p.page for p in positions} == set(range(1, pages + 1))


def test_rendering_is_reproducible(invoices: list[BusinessDocument]) -> None:
    document = replace(_invoice(invoices, "fr"), electronic_format=ElectronicFormat.FACTUR_X)
    (first,) = PdfDocumentRenderer().render([document])
    (second,) = PdfDocumentRenderer().render([document])
    assert first == second


def test_factur_x_embeds_the_cii_and_has_no_separate_xml(invoices: list[BusinessDocument]) -> None:
    document = replace(_invoice(invoices, "fr"), electronic_format=ElectronicFormat.FACTUR_X)
    (rendered,) = PdfDocumentRenderer().render([document])
    _name, xml = get_xml_from_pdf(rendered.pdf, check_xsd=True)
    assert rendered.xml is None
    assert document.number.encode() in xml


def test_xrechnung_declares_its_specification(invoices: list[BusinessDocument]) -> None:
    document = replace(_invoice(invoices, "de"), electronic_format=ElectronicFormat.XRECHNUNG)
    (rendered,) = PdfDocumentRenderer().render([document])
    assert rendered.xml is not None
    root = etree.fromstring(rendered.xml)
    assert [e.text for e in root.iter("{*}CustomizationID")] == [XRECHNUNG_ID]


def test_credit_note_in_ubl_refers_to_the_invoice(invoices: list[BusinessDocument]) -> None:
    invoice = replace(_invoice(invoices, "de"), electronic_format=ElectronicFormat.UBL)
    credit = replace(invoice, kind=DocumentKind.CREDIT_NOTE, invoice_number=invoice.number)
    root = etree.fromstring(electronic_xml(credit))
    assert etree.QName(root).localname == "CreditNote"
    assert invoice.number in [e.text for e in root.iter("{*}ID")]


def test_plain_pdf_supplier_has_no_electronic_file(invoices: list[BusinessDocument]) -> None:
    document = replace(_invoice(invoices, "fr"), electronic_format=None)
    (rendered,) = PdfDocumentRenderer().render([document])
    assert rendered.xml is None
    with pytest.raises(ValueError, match="pas de format électronique"):
        electronic_xml(document)


def test_an_order_never_gets_an_electronic_invoice(invoices: list[BusinessDocument]) -> None:
    order = replace(
        _invoice(invoices, "fr"),
        kind=DocumentKind.ORDER,
        electronic_format=ElectronicFormat.CII,
    )
    with pytest.raises(ValueError, match="pas de format électronique"):
        electronic_xml(order)

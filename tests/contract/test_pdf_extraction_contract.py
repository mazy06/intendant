"""Contrat de lecture positionnée partagé par le faux et PDFium."""

from __future__ import annotations

import io

import pytest
from reportlab.pdfgen.canvas import Canvas

from intendant.documents.application.errors import ExtractionUnavailableError
from intendant.documents.application.ports import PositionedPdfReader
from intendant.documents.infrastructure.extraction_pdf import PdfiumPositionedReader
from tests.fakes.extraction import FixedPdfReader

pytestmark = pytest.mark.contract


def _pdf(*, additional_text: str = "") -> bytes:
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=(300, 400), invariant=True)
    canvas.drawString(20, 370, "Facture F-42")
    if additional_text:
        canvas.setFillColorRGB(1, 1, 1)
        canvas.drawString(20, 300, additional_text)
    canvas.save()
    return buffer.getvalue()


@pytest.mark.parametrize("reader", [FixedPdfReader(), PdfiumPositionedReader()])
def test_lecture_et_localisation(reader: PositionedPdfReader) -> None:
    with reader.open(_pdf()) as pdf:
        assert pdf.pages == ("Facture F-42",)
        assert not pdf.locate(0, "Facture F-42")
        assert not pdf.locate(2, "Facture F-42")
        assert not pdf.locate(1, "Facture F-43")
        (box,) = pdf.locate(1, "Facture F-42")
        left, top, right, bottom = box
        assert 0 < left < right < 300
        assert 0 < top < bottom < 400


@pytest.mark.parametrize("reader", [FixedPdfReader(), PdfiumPositionedReader()])
def test_pdf_illisible(reader: PositionedPdfReader) -> None:
    with pytest.raises(ExtractionUnavailableError, match="pdf_illisible"), reader.open(b"invalide"):
        pytest.fail("un PDF illisible a été ouvert")


def test_texte_blanc_ne_sert_pas_de_preuve() -> None:
    with PdfiumPositionedReader().open(_pdf(additional_text="Montant 9999.99")) as pdf:
        assert not pdf.locate(1, "Montant 9999.99")
        assert not pdf.locate(1, "9999")

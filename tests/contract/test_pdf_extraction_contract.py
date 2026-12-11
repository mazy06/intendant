"""Contrat de lecture positionnée partagé par le faux et PDFium."""

from __future__ import annotations

import io
import shutil
from contextlib import closing
from typing import Never

import pypdfium2 as pdfium
import pytest
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from intendant.documents.application.errors import ExtractionUnavailableError
from intendant.documents.application.ports import PositionedPdfReader
from intendant.documents.infrastructure.extraction_ocr import TesseractOcr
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


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract non installé")
def test_tesseract_localise_une_facture_allemande_dans_un_pdf_mixte() -> None:
    source = io.BytesIO()
    text = Canvas(source, pagesize=(300, 400), invariant=True)
    text.setFont("Helvetica", 22)
    text.drawString(35, 310, "Rechnung F-42")
    text.save()

    mixed = io.BytesIO()
    canvas = Canvas(mixed, pagesize=(300, 400), invariant=True)
    canvas.drawString(20, 370, "Lettre")
    canvas.showPage()
    with (
        pdfium.PdfDocument(source.getvalue()) as document,
        closing(document[0]) as page,
        closing(page.render(scale=3)) as bitmap,
        bitmap.to_pil() as image,
    ):
        canvas.drawImage(ImageReader(image), 0, 0, width=300, height=400)
    canvas.save()

    with PdfiumPositionedReader(TesseractOcr()).open(mixed.getvalue()) as pdf:
        assert pdf.pages == ("Lettre", "Rechnung F-42")
        assert not pdf.locate(1, "Rechnung F-42")
        ((left, top, right, bottom),) = pdf.locate(2, "Rechnung F-42")
        assert 32 <= left <= 40 < right < 200
        assert 70 <= top < bottom <= 95


def test_rendu_trop_grand_refuse_avant_ocr() -> None:
    source = io.BytesIO()
    canvas = Canvas(source, pagesize=(2_000, 2_000), invariant=True)
    canvas.showPage()
    canvas.save()

    def run_inattendu(*_: object, **__: object) -> Never:
        pytest.fail("un rendu hors borne a été envoyé à Tesseract")

    reader = PdfiumPositionedReader(TesseractOcr(run=run_inattendu))
    with (
        pytest.raises(ExtractionUnavailableError, match="ocr_hors_borne"),
        reader.open(source.getvalue()),
    ):
        pytest.fail("un PDF hors borne a été ouvert")

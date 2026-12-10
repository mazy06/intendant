"""Adaptateur du port `DocumentRenderer` : PDF ReportLab et formats électroniques."""

from __future__ import annotations

from morphic.demo.domain.documents import BusinessDocument, ElectronicFormat, RenderedDocument
from morphic.demo.infrastructure.einvoice import electronic_xml, factur_x
from morphic.demo.infrastructure.pdf import render_pdf


class PdfDocumentRenderer:
    def render(self, document: BusinessDocument) -> RenderedDocument:
        pdf, positions = render_pdf(document)
        if document.electronic_format is None:
            return RenderedDocument(document, pdf, positions)
        if document.electronic_format is ElectronicFormat.FACTUR_X:
            return RenderedDocument(document, factur_x(pdf, document), positions)
        return RenderedDocument(document, pdf, positions, electronic_xml(document))

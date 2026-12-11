"""Adaptateur du port `DocumentRenderer` : PDF ReportLab, scans et formats électroniques."""

from __future__ import annotations

from collections.abc import Sequence

from intendant.demo.domain.documents import (
    BusinessDocument,
    DefectKind,
    ElectronicFormat,
    FieldPosition,
    RenderedDocument,
)
from intendant.demo.infrastructure.einvoice import electronic_xml, factur_x
from intendant.demo.infrastructure.pdf import render_pdf
from intendant.demo.infrastructure.scan import scan


class PdfDocumentRenderer:
    def render(self, documents: Sequence[BusinessDocument]) -> tuple[RenderedDocument, ...]:
        pdf, positions = render_pdf(documents)
        if len(documents) > 1:
            return tuple(
                RenderedDocument(document, pdf, found)
                for document, found in zip(documents, positions, strict=True)
            )
        return (_single(documents[0], pdf, positions[0]),)


def _single(
    document: BusinessDocument, pdf: bytes, positions: tuple[FieldPosition, ...]
) -> RenderedDocument:
    defect = document.defect
    if defect is not None and defect.kind is DefectKind.SCAN:
        pdf, positions = scan(pdf, positions, defect)
    if document.electronic_format is None:
        return RenderedDocument(document, pdf, positions)
    if document.electronic_format is ElectronicFormat.FACTUR_X:
        return RenderedDocument(document, factur_x(pdf, document), positions)
    return RenderedDocument(document, pdf, positions, electronic_xml(document))

"""Adaptateur `PageCounter` : nombre de pages d'un PDF lu par pdfium, sans rendu."""

from __future__ import annotations

import pypdfium2 as pdfium


class PdfiumPageCounter:
    def pages(self, content: bytes) -> int | None:
        try:
            document = pdfium.PdfDocument(content)
        except pdfium.PdfiumError:
            return None
        try:
            return len(document)
        finally:
            document.close()

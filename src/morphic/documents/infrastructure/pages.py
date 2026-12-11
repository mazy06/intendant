"""Adaptateurs pdfium, sans rendu : `PageCounter` (nombre de pages) et `PdfText` (texte)."""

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


class PdfiumText:
    """Texte visible de toutes les pages, tel que pdfium le lit ; vide si illisible."""

    def text(self, content: bytes) -> str:
        try:
            document = pdfium.PdfDocument(content)
        except pdfium.PdfiumError:
            return ""
        try:
            parts = []
            for page in document:
                textpage = page.get_textpage()
                parts.append(textpage.get_text_range())
                textpage.close()
                page.close()
            return "\n".join(parts)
        finally:
            document.close()

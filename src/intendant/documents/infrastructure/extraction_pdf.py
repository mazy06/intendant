"""Lecture locale des PDF texte et de leurs positions, sans rendu ni OCR."""

from __future__ import annotations

import math
from collections.abc import Iterator
from contextlib import closing, contextmanager
from ctypes import byref, c_uint
from dataclasses import dataclass

import pypdfium2 as pdfium
from pypdfium2 import raw

from intendant.documents.application.errors import ExtractionUnavailableError
from intendant.documents.application.ports import PositionedPdf
from intendant.documents.domain.extraction import Box

_MAX_CHARACTERS = 40_000
_MAX_PAGES = 100
_WHITE = 255
_NEIGHBOURS = 2
_QUARTER_TURN = 90
_HALF_TURN = 180
_THREE_QUARTER_TURN = 270
_RENDERMODE_WITHOUT_PAINT = (raw.FPDF_TEXTRENDERMODE_INVISIBLE, raw.FPDF_TEXTRENDERMODE_CLIP)
_FILL_ONLY = (raw.FPDF_TEXTRENDERMODE_FILL, raw.FPDF_TEXTRENDERMODE_FILL_CLIP)


class PdfiumPositionedReader:
    @contextmanager
    def open(self, content: bytes) -> Iterator[PositionedPdf]:
        """Lit le texte en O(C) pour C caractères, sans tronquer une page."""
        try:
            with pdfium.PdfDocument(content) as document:
                yield _PdfiumPositionedPdf(document, _page_texts(document))
        except (pdfium.PdfiumError, UnicodeError):
            raise ExtractionUnavailableError("pdf_illisible") from None


@dataclass(frozen=True, slots=True)
class _PdfiumPositionedPdf:
    document: pdfium.PdfDocument
    pages: tuple[str, ...]

    def locate(self, page: int, quote: str) -> tuple[Box, ...]:
        """Cherche la citation exacte sur une page, en O(C) pour C caractères de la page."""
        if not 1 <= page <= len(self.pages) or not quote.strip():
            return ()
        try:
            with (
                closing(self.document[page - 1]) as source,
                closing(source.get_textpage()) as text,
                closing(text.search(quote, match_case=True, match_whole_word=True)) as matches,
            ):
                match = matches.get_next()
                if match is None or matches.get_next() is not None:
                    return ()
                return _boxes(source, text, *match)
        except (pdfium.PdfiumError, UnicodeError):
            return ()


def _page_texts(document: pdfium.PdfDocument) -> tuple[str, ...]:
    if len(document) > _MAX_PAGES:
        raise ExtractionUnavailableError("pdf_texte_hors_borne")
    remaining = _MAX_CHARACTERS
    pages: list[str] = []
    for index in range(len(document)):
        with closing(document[index]) as page, closing(page.get_textpage()) as text:
            remaining -= text.count_chars()
            if remaining < 0:
                raise ExtractionUnavailableError("pdf_texte_hors_borne")
            pages.append(text.get_text_bounded())
    if not pages or any(not page.strip() for page in pages):
        raise ExtractionUnavailableError("page_sans_texte")
    return tuple(pages)


def _boxes(
    page: pdfium.PdfPage, text: pdfium.PdfTextPage, start: int, count: int
) -> tuple[Box, ...]:
    if not _whole_number_at_edges(text, start, count):
        return ()
    if any(not _painted(text, position) for position in range(start, start + count)):
        return ()
    viewport = page.get_bbox()
    rotation = page.get_rotation()
    boxes = tuple(text.get_rect(i) for i in range(text.count_rects(start, count)))
    if any(not _inside(box, viewport) for box in boxes):
        return ()
    return tuple(_display_box(box, viewport, rotation) for box in boxes)


def _whole_number_at_edges(text: pdfium.PdfTextPage, start: int, count: int) -> bool:
    """Refuse une citation qui retranche le signe ou la fraction d'un nombre."""
    end = start + count
    left_count = min(_NEIGHBOURS, start)
    right_count = min(_NEIGHBOURS, text.count_chars() - end)
    left = text.get_text_range(start - left_count, left_count) if left_count else ""
    right = text.get_text_range(end, right_count) if right_count else ""
    first = text.get_text_range(start, 1)
    last = text.get_text_range(end - 1, 1)
    clipped_left = first.isdigit() and (
        left.endswith(("+", "-", "\u2212")) or _digit_separator(left)
    )
    clipped_right = last.isdigit() and _digit_separator(right[::-1])
    return not (clipped_left or clipped_right)


def _digit_separator(pair: str) -> bool:
    return len(pair) == _NEIGHBOURS and pair[0].isdigit() and pair[1] in ".,\u2019' \xa0\u202f"


def _painted(text: pdfium.PdfTextPage, position: int) -> bool:
    obj = text.get_textobj(position)
    if obj is None:  # PDFium insère des espaces entre les objets.
        return True
    mode = raw.FPDFTextObj_GetTextRenderMode(obj)
    if mode in _RENDERMODE_WITHOUT_PAINT:
        return False
    return mode not in _FILL_ONLY or _has_ink(obj)


def _has_ink(obj: pdfium.PdfTextObj) -> bool:
    red, green, blue, alpha = c_uint(), c_uint(), c_uint(), c_uint()
    if not raw.FPDFPageObj_GetFillColor(obj, byref(red), byref(green), byref(blue), byref(alpha)):
        return False
    return alpha.value > 0 and min(red.value, green.value, blue.value) < _WHITE


def _inside(box: Box, viewport: Box) -> bool:
    left, bottom, right, top = box
    xmin, ymin, xmax, ymax = viewport
    return (
        all(math.isfinite(value) for value in box)
        and xmin <= left < right <= xmax
        and ymin <= bottom < top <= ymax
    )


def _display_box(box: Box, viewport: Box, rotation: int) -> Box:
    left, bottom, right, top = box
    xmin, ymin, xmax, ymax = viewport
    if rotation == _QUARTER_TURN:
        return bottom - ymin, left - xmin, top - ymin, right - xmin
    if rotation == _HALF_TURN:
        return xmax - right, bottom - ymin, xmax - left, top - ymin
    if rotation == _THREE_QUARTER_TURN:
        return ymax - top, xmax - right, ymax - bottom, xmax - left
    return left - xmin, ymax - top, right - xmin, ymax - bottom

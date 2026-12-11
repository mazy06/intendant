"""Lecture locale des PDF et de leurs positions, avec OCR à la demande."""

from __future__ import annotations

import math
from collections.abc import Iterator
from contextlib import closing, contextmanager
from ctypes import byref, c_uint
from dataclasses import dataclass
from time import monotonic

import pypdfium2 as pdfium
from pypdfium2 import raw

from intendant.documents.application.errors import ExtractionUnavailableError
from intendant.documents.application.ports import PositionedPdf
from intendant.documents.domain.extraction import Box
from intendant.documents.infrastructure.extraction_ocr import OCR_SCALE, OcrPage, TesseractOcr

_MAX_CHARACTERS = 40_000
_MAX_PAGES = 100
_MAX_OCR_PAGES = 8
_MAX_OCR_PAGE_PIXELS = 6_000_000
_MAX_OCR_PIXELS = 24_000_000
_OCR_DEADLINE_SECONDS = 30
_WHITE = 255
_NEIGHBOURS = 2
_QUARTER_TURN = 90
_HALF_TURN = 180
_THREE_QUARTER_TURN = 270
_RENDERMODE_WITHOUT_PAINT = (raw.FPDF_TEXTRENDERMODE_INVISIBLE, raw.FPDF_TEXTRENDERMODE_CLIP)
_FILL_ONLY = (raw.FPDF_TEXTRENDERMODE_FILL, raw.FPDF_TEXTRENDERMODE_FILL_CLIP)


@dataclass(frozen=True, slots=True)
class PdfiumPositionedReader:
    ocr: TesseractOcr | None = None

    @contextmanager
    def open(self, content: bytes) -> Iterator[PositionedPdf]:
        """Lit les pages dans l'ordre et conserve leurs positions d'origine."""
        try:
            with pdfium.PdfDocument(content) as document:
                pages, scans = _page_texts(document, self.ocr)
                yield _PdfiumPositionedPdf(document, pages, scans)
        except (pdfium.PdfiumError, UnicodeError):
            raise ExtractionUnavailableError("pdf_illisible") from None


@dataclass(frozen=True, slots=True)
class _PdfiumPositionedPdf:
    document: pdfium.PdfDocument
    pages: tuple[str, ...]
    scans: dict[int, OcrPage]

    def locate(self, page: int, quote: str) -> tuple[Box, ...]:
        """Cherche la citation exacte sur une page, en O(C) pour C caractères de la page."""
        if not 1 <= page <= len(self.pages) or not quote.strip():
            return ()
        if scan := self.scans.get(page):
            return scan.locate(quote)
        try:
            with (
                closing(self.document[page - 1]) as source,
                closing(source.get_textpage()) as text,
                closing(text.search(quote, match_case=True, match_whole_word=True)) as matches,
            ):
                match = matches.get_next()
                return _boxes(source, text, *match) if match and not matches.get_next() else ()
        except (pdfium.PdfiumError, UnicodeError):
            return ()


def _page_texts(
    document: pdfium.PdfDocument, ocr: TesseractOcr | None
) -> tuple[tuple[str, ...], dict[int, OcrPage]]:
    if len(document) > _MAX_PAGES:
        raise ExtractionUnavailableError("pdf_texte_hors_borne")
    remaining = _MAX_CHARACTERS
    pages: list[str] = []
    scans: dict[int, OcrPage] = {}
    budget = _OcrBudget()
    for index in range(len(document)):
        with closing(document[index]) as page, closing(page.get_textpage()) as text:
            if text.count_chars() > remaining:
                raise ExtractionUnavailableError("pdf_texte_hors_borne")
            content = text.get_text_bounded()
            if not content.strip() or not any(
                _painted(text, position) and text.get_text_range(position, 1).strip()
                for position in range(text.count_chars())
            ):
                if ocr is None:
                    raise ExtractionUnavailableError("page_sans_texte")
                scan = ocr.recognize(page, deadline=budget.reserve(page))
                scans[index + 1] = scan
                content = scan.text
                if not content:
                    raise ExtractionUnavailableError("ocr_sans_texte")
            remaining -= len(content)
            if remaining < 0:
                raise ExtractionUnavailableError("pdf_texte_hors_borne")
            pages.append(content)
    if not pages:
        raise ExtractionUnavailableError("page_sans_texte")
    return tuple(pages), scans


@dataclass(slots=True)
class _OcrBudget:
    pages: int = 0
    pixels: int = 0
    deadline: float | None = None

    def reserve(self, page: pdfium.PdfPage) -> float:
        width, height = page.get_size()
        if not all(math.isfinite(side) and side > 0 for side in (width, height)):
            raise ExtractionUnavailableError("ocr_hors_borne")
        pixels = math.ceil(width * OCR_SCALE) * math.ceil(height * OCR_SCALE)
        self.pages += 1
        self.pixels += pixels
        if (
            self.pages > _MAX_OCR_PAGES
            or pixels > _MAX_OCR_PAGE_PIXELS
            or self.pixels > _MAX_OCR_PIXELS
        ):
            raise ExtractionUnavailableError("ocr_hors_borne")
        now = monotonic()
        if self.deadline is None:
            self.deadline = now + _OCR_DEADLINE_SECONDS
        if self.deadline <= now:
            raise ExtractionUnavailableError("ocr_delai_depasse")
        return self.deadline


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

"""Lecture positionnée selon le format visuel admis par l'ingestion."""

from __future__ import annotations

import io
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from PIL import Image, ImageSequence

from intendant.documents.application.errors import ExtractionUnavailableError
from intendant.documents.application.ports import PositionedDocument
from intendant.documents.domain.extraction import Box
from intendant.documents.domain.ingestion import Mime, detect_mime
from intendant.documents.infrastructure.extraction_ocr import OcrBudget, OcrPage, TesseractOcr
from intendant.documents.infrastructure.extraction_pdf import PdfiumPositionedReader

_FORMATS = {Mime.PNG: "PNG", Mime.JPEG: "JPEG", Mime.TIFF: "TIFF"}
_MAX_CHARACTERS = 40_000


@dataclass(frozen=True, slots=True)
class PositionedVisualReader:
    ocr: TesseractOcr

    @contextmanager
    def open(self, content: bytes) -> Iterator[PositionedDocument]:
        mime = detect_mime(content)
        if mime is Mime.PDF:
            with PdfiumPositionedReader(self.ocr).open(content) as pdf:
                yield pdf
        elif mime in _FORMATS:
            yield self._read_image(content, _FORMATS[mime])
        else:
            raise ExtractionUnavailableError("sans_source_visuelle")

    def _read_image(self, content: bytes, image_format: str) -> _PositionedImage:
        budget = OcrBudget()
        texts: list[str] = []
        frames: list[OcrPage] = []
        remaining = _MAX_CHARACTERS
        try:
            with Image.open(io.BytesIO(content), formats=[image_format]) as image:
                if image_format != "TIFF" and getattr(image, "is_animated", False):
                    raise ExtractionUnavailableError("image_animee")
                for frame in ImageSequence.Iterator(image):
                    deadline = budget.reserve(*frame.size)
                    page = self.ocr.recognize_image(frame, deadline=deadline)
                    text = page.text
                    if not text:
                        raise ExtractionUnavailableError("ocr_sans_texte")
                    remaining -= len(text)
                    if remaining < 0:
                        raise ExtractionUnavailableError("ocr_hors_borne")
                    texts.append(text)
                    frames.append(page)
        except Image.DecompressionBombError:
            raise ExtractionUnavailableError("ocr_hors_borne") from None
        except (OSError, ValueError, SyntaxError):
            raise ExtractionUnavailableError("image_illisible") from None
        return _PositionedImage(tuple(texts), tuple(frames))


@dataclass(frozen=True, slots=True)
class _PositionedImage:
    pages: tuple[str, ...]
    frames: tuple[OcrPage, ...]

    def locate(self, page: int, quote: str) -> tuple[Box, ...]:
        return self.frames[page - 1].locate(quote) if 1 <= page <= len(self.frames) else ()

"""OCR local Tesseract et localisation des citations sur le PDF original."""

from __future__ import annotations

import io
import os
import re
import subprocess
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from time import monotonic

import pypdfium2 as pdfium

from intendant.documents.application.errors import ExtractionUnavailableError
from intendant.documents.domain.extraction import Box

OCR_DPI = 200
OCR_SCALE = OCR_DPI / 72
_TIMEOUT_SECONDS = 8
_MAX_TSV_BYTES = 1_000_000
_WORD_LEVEL = "5"
_GROUPED_DIGITS = re.compile(r"\d{3}(?:[.,]\d+)?")
_SIGNS = ("+", "-", "\u2212")
_TSV_HEADER = (
    "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
)


@dataclass(frozen=True, slots=True)
class _Word:
    text: str
    box: Box


@dataclass(frozen=True, slots=True)
class OcrPage:
    lines: tuple[tuple[_Word, ...], ...]

    @property
    def text(self) -> str:
        return "\n".join(" ".join(word.text for word in line) for line in self.lines)

    @classmethod
    def from_tsv(
        cls, output: bytes, pixels: tuple[int, int], points: tuple[float, float]
    ) -> OcrPage:
        if len(output) > _MAX_TSV_BYTES:
            raise ExtractionUnavailableError("ocr_hors_borne")
        try:
            rows = output.decode().splitlines()
            if not rows or rows[0] != _TSV_HEADER:
                raise ExtractionUnavailableError("ocr_sortie_invalide")
            lines: dict[tuple[str, ...], list[_Word]] = {}
            for row in rows[1:]:
                columns = row.split("\t", 11)
                if columns[0] != _WORD_LEVEL:
                    continue
                word = _parse_word(columns, pixels, points)
                if word:
                    lines.setdefault(tuple(columns[1:5]), []).append(word)
        except (ValueError, IndexError):
            raise ExtractionUnavailableError("ocr_sortie_invalide") from None
        return cls(tuple(tuple(line) for line in lines.values()))

    def locate(self, quote: str) -> tuple[Box, ...]:
        terms = quote.split()
        if not terms:
            return ()
        found = None
        for line in self.lines:
            words = [word.text for word in line]
            for start in range(len(words) - len(terms) + 1):
                end = start + len(terms)
                if words[start:end] != terms:
                    continue
                if found is not None or _cuts_number(words, start, end):
                    return ()
                found = _enclosing_box(line[start:end])
        return (found,) if found is not None else ()


def _parse_word(
    columns: list[str], pixels: tuple[int, int], points: tuple[float, float]
) -> _Word | None:
    left, top, width, height = (int(value) for value in columns[6:10])
    text = columns[11].strip()
    if not text:
        return None
    right, bottom = left + width, top + height
    if not (0 <= left < right <= pixels[0] and 0 <= top < bottom <= pixels[1]):
        raise ValueError
    x, y = points[0] / pixels[0], points[1] / pixels[1]
    return _Word(text, (left * x, top * y, right * x, bottom * y))


def _cuts_number(words: list[str], start: int, end: int) -> bool:
    before = words[start - 1] if start else ""
    after = words[end] if end < len(words) else ""
    return bool(
        (before.endswith(_SIGNS) and words[start][:1].isdigit())
        or (before[-1:].isdigit() and _GROUPED_DIGITS.fullmatch(words[start]))
        or (words[end - 1][-1:].isdigit() and _GROUPED_DIGITS.fullmatch(after))
    )


def _enclosing_box(words: tuple[_Word, ...]) -> Box:
    return (
        min(word.box[0] for word in words),
        min(word.box[1] for word in words),
        max(word.box[2] for word in words),
        max(word.box[3] for word in words),
    )


@dataclass(frozen=True, slots=True)
class TesseractOcr:
    run: Callable[..., subprocess.CompletedProcess[bytes]] = subprocess.run

    def recognize(self, page: pdfium.PdfPage, *, deadline: float) -> OcrPage:
        with closing(page.render(scale=OCR_SCALE, grayscale=True)) as bitmap:
            buffer = io.BytesIO()
            with bitmap.to_pil() as image:
                image.save(buffer, format="PNG")
            return OcrPage.from_tsv(
                self._recognize_png(buffer.getvalue(), deadline),
                (bitmap.width, bitmap.height),
                page.get_size(),
            )

    def _recognize_png(self, content: bytes, deadline: float) -> bytes:
        time_left = deadline - monotonic()
        if time_left <= 0:
            raise ExtractionUnavailableError("ocr_delai_depasse")
        command = [
            "tesseract",
            "stdin",
            "stdout",
            "-l",
            "eng+fra+deu",
            "--dpi",
            str(OCR_DPI),
            "tsv",
        ]
        try:
            result = self.run(
                command,
                input=content,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=min(_TIMEOUT_SECONDS, time_left),
                check=True,
                env={"PATH": os.environ.get("PATH", os.defpath), "OMP_THREAD_LIMIT": "1"},
            )
        except subprocess.TimeoutExpired:
            raise ExtractionUnavailableError("ocr_delai_depasse") from None
        except (OSError, subprocess.CalledProcessError):
            raise ExtractionUnavailableError("ocr_indisponible") from None
        return result.stdout

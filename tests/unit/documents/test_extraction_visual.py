"""Vérification des dimensions et de l'ordre des images source."""

import io
import subprocess
from typing import Never

import pytest
from PIL import Image

from intendant.documents.application.errors import ExtractionUnavailableError
from intendant.documents.infrastructure.extraction_ocr import TesseractOcr
from intendant.documents.infrastructure.extraction_visual import PositionedVisualReader

pytestmark = pytest.mark.unit


def _interdit(*_: object, **__: object) -> Never:
    pytest.fail("l'image refusée a été envoyée à l'OCR")


def test_image_hors_borne_refusee_avant_ocr() -> None:
    content = io.BytesIO()
    with Image.new("L", (3_000, 3_000)) as image:
        image.save(content, format="PNG")

    reader = PositionedVisualReader(TesseractOcr(run=_interdit))
    with (
        pytest.raises(ExtractionUnavailableError, match="ocr_hors_borne"),
        reader.open(content.getvalue()),
    ):
        pytest.fail("image hors borne ouverte")


def test_png_corrompu_signale_avant_ocr() -> None:
    reader = PositionedVisualReader(TesseractOcr(run=_interdit))
    with (
        pytest.raises(ExtractionUnavailableError, match="image_illisible"),
        reader.open(b"\x89PNG\r\n\x1a\n"),
    ):
        pytest.fail("image corrompue ouverte")


def test_localisation_dans_le_second_feuillet_tiff() -> None:
    content = io.BytesIO()
    with Image.new("L", (90, 120)) as first, Image.new("L", (180, 240)) as second:
        first.save(content, format="TIFF", save_all=True, append_images=[second])

    def run(command: list[str], *, input: bytes, **_: object) -> subprocess.CompletedProcess[bytes]:
        with Image.open(io.BytesIO(input)) as rendered:
            left = rendered.width // 3
            text = f"Pièce-{rendered.width}"
        header = (
            "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\t"
            "left\ttop\twidth\theight\tconf\ttext"
        )
        return subprocess.CompletedProcess(
            command, 0, f"{header}\n5\t1\t1\t1\t1\t1\t{left}\t10\t15\t12\t94\t{text}".encode()
        )

    with PositionedVisualReader(TesseractOcr(run=run)).open(content.getvalue()) as document:
        assert document.pages == ("Pièce-90", "Pièce-180")
        assert not document.locate(1, "Pièce-180")
        assert document.locate(2, "Pièce-180") == ((60, 10, 75, 22),)

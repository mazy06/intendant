"""Vérification locale des preuves produites depuis la sortie TSV."""

import pytest

from intendant.documents.application.errors import ExtractionUnavailableError
from intendant.documents.infrastructure.extraction_ocr import OcrPage

HEADER = (
    "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
)


def _tsv(*words: str) -> bytes:
    rows = [
        f"5\t1\t1\t1\t1\t{index}\t{index * 20}\t10\t15\t12\t94\t{word}"
        for index, word in enumerate(words, 1)
    ]
    return "\n".join([HEADER, *rows]).encode()


def test_localisation_d_une_citation_complete_en_points() -> None:
    page = OcrPage.from_tsv(_tsv("Total", "120,00"), (200, 200), (100, 100))

    assert page.text == "Total 120,00"
    assert page.locate("Total 120,00") == ((10, 5, 27.5, 11),)
    assert not page.locate("120")


def test_citation_ambigue_ou_montant_coupe() -> None:
    page = OcrPage.from_tsv(_tsv("TTC", "TTC", "1", "200,00"), (200, 200), (100, 100))

    assert not page.locate("TTC")
    assert not page.locate("200,00")
    assert not page.locate("TTC 1")
    assert page.locate("1 200,00")


def test_coordonnees_hors_page_refusees() -> None:
    with pytest.raises(ExtractionUnavailableError, match="ocr_sortie_invalide"):
        OcrPage.from_tsv(_tsv("TTC"), (25, 200), (10, 100))

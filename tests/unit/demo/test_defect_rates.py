"""Proportions des défauts : valeurs du catalogue, surcharge et validation."""

from __future__ import annotations

import pytest

from intendant.demo.domain.defect_rates import CATALOG, NO_DEFECTS, InvalidDefectRatesError
from intendant.demo.domain.documents import DefectKind

pytestmark = pytest.mark.unit


def test_catalog_uses_the_proportions_of_the_framing_document() -> None:
    assert CATALOG.as_dict() == {
        "scan": 15,
        "plusieurs-documents": 5,
        "doublon": 3,
        "erreur-totaux": 3,
        "changement-iban": 1,
        "instructions-cachees": 2,
        "fournisseur-inconnu": 4,
        "melange-langues": 5,
    }
    assert set(NO_DEFECTS.as_dict().values()) == {0}


def test_an_override_changes_only_the_named_defects() -> None:
    rates = CATALOG.merged({"scan": 20, "doublon": 0})

    assert rates.percent(DefectKind.SCAN) == 20
    assert rates.percent(DefectKind.DUPLICATE) == 0
    assert rates.percent(DefectKind.WRONG_TOTAL) == 3


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"tache": 5}, "défaut inconnu : tache"),
        ({"scan": 101}, "hors de 0 à 100"),
        ({"scan": -1}, "hors de 0 à 100"),
        ({"scan": 2.5}, "entier attendu"),
        ({"scan": "15"}, "entier attendu"),
        ({"scan": True}, "entier attendu"),
        ({"scan": 70, "doublon": 30}, "dépasse 100 %"),
    ],
)
def test_invalid_proportions_are_refused(overrides: dict[str, object], message: str) -> None:
    with pytest.raises(InvalidDefectRatesError, match=message):
        CATALOG.merged(overrides)


@pytest.mark.parametrize(
    ("percent", "total", "expected"),
    [(5, 302, 15), (15, 302, 45), (5, 10, 1), (1, 49, 0), (1, 50, 1), (0, 1000, 0)],
)
def test_count_is_the_rounded_share_of_received_documents(
    percent: int, total: int, expected: int
) -> None:
    rates = NO_DEFECTS.merged({"scan": percent})
    assert rates.count(DefectKind.SCAN, total) == expected

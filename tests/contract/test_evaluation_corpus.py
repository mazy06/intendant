import json
from pathlib import Path

import pytest

from intendant.gouvernance.application.evaluation import EvaluationError
from intendant.gouvernance.infrastructure.corpus import read_corpus

_CASE = {
    "id": "test-eval",
    "uo": "exemple/bu",
    "langue": "fr",
    "format": "pdf",
    "source": "Facture",
    "attendus": {"raison": {"valeur": None}},
    "rejeu": [],
}


def baseline(directory: Path, **options: object) -> None:
    (directory / "reference.json").write_text(
        json.dumps(
            {
                "seuil": "0.95",
                "tolerance_regression": "0.02",
                "groupes": {"global": {"reussis": 1, "total": 1}},
                **options,
            }
        ),
        encoding="utf-8",
    )


def test_rejects_duplicate_case_identifiers(tmp_path: Path) -> None:
    (tmp_path / "corpus.jsonl").write_text((json.dumps(_CASE) + "\n") * 2, encoding="utf-8")
    baseline(tmp_path)
    with pytest.raises(EvaluationError, match="répété à la ligne 2"):
        read_corpus(tmp_path)


@pytest.mark.parametrize("threshold", ["1.001", "-0.01", "NaN"])
def test_rejects_invalid_thresholds(tmp_path: Path, threshold: str) -> None:
    (tmp_path / "corpus.jsonl").write_text(json.dumps(_CASE), encoding="utf-8")
    baseline(tmp_path, seuil=threshold)
    with pytest.raises(EvaluationError, match="compris entre 0 et 1"):
        read_corpus(tmp_path)


def test_rejects_invalid_case_without_printing_fixture_values(tmp_path: Path) -> None:
    case = {**_CASE, "attendus": {"raison": {"valeur": "secret-fictif", "tolerance": "1"}}}
    (tmp_path / "corpus.jsonl").write_text(json.dumps(case), encoding="utf-8")
    baseline(tmp_path)
    with pytest.raises(EvaluationError, match="Cas d'évaluation invalide à la ligne 1") as error:
        read_corpus(tmp_path)
    assert "secret-fictif" not in str(error.value)

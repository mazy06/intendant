from decimal import Decimal

import pytest

from intendant.gouvernance.application.evaluation import EvaluationError, evaluate
from intendant.gouvernance.domain.evaluation import Baseline, Check, Scalar, Score, Violation


@pytest.mark.parametrize(
    ("value", "expected", "tolerance", "passes"),
    [
        ("119.00", "119.01", "0.01", True),
        ("119.00", "119.02", "0.01", False),
        (120, "120", None, False),
        (True, 1, None, False),
        (None, None, None, True),
        ("NaN", "120.00", "0.01", False),
        ("Infinity", "120.00", "0.01", False),
        ("invalide", "120.00", "0.01", False),
        ("1e999999", "120.00", "0.01", False),
    ],
)
def test_checks_are_exact_or_within_the_inclusive_decimal_tolerance(
    value: Scalar, expected: Scalar, tolerance: str | None, passes: bool
) -> None:
    check = Check(expected, Decimal(tolerance) if tolerance is not None else None)
    assert check.passes({"champs": {"total": value}}, "champs.total") == passes


def test_a_missing_field_is_distinct_from_explicit_null() -> None:
    assert not Check(None).passes({"champs": {}}, "champs.total")
    assert not Check(None).passes({"champs": "incorrect"}, "champs.total")


def test_a_regression_can_block_even_if_the_current_score_passes_the_threshold() -> None:
    baseline = Baseline(Decimal("0.90"), Decimal("0.02"), {"global": Score(100, 100)})
    assert baseline.violations({"global": Score(98, 100)}) == []
    assert baseline.violations({"global": Score(97, 100)}) == [Violation("global", "regression")]


def test_missing_groups_and_shrunken_corpus_block_at_identical_scores() -> None:
    baseline = Baseline(
        Decimal("0.90"), Decimal("0.02"), {"global": Score(12, 12), "langue:fr": Score(6, 6)}
    )
    assert baseline.violations({"global": Score(11, 11), "langue:de": Score(5, 5)}) == [
        Violation("global", "couverture"),
        Violation("langue:de", "groupe_manquant"),
        Violation("langue:fr", "groupe_manquant"),
    ]


def test_empty_corpus_cannot_pass() -> None:
    with pytest.raises(EvaluationError, match="corpus est vide"):
        evaluate((), Baseline(Decimal("0"), Decimal("0"), {}), lambda _: {})

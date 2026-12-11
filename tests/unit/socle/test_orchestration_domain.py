"""Domaine de l'orchestration : état d'un traitement, droit de décider, règle d'approbation."""

from __future__ import annotations

from decimal import Decimal

import pytest

from intendant.socle.orchestration.domain.approbation import ExpenseRequest, needs_human_approval
from intendant.socle.orchestration.domain.run import (
    Decision,
    DecisionRefusedError,
    InvalidRunRequestError,
    RunRequest,
    RunState,
    RunStatus,
    check_decision,
)

pytestmark = pytest.mark.unit

WAITING = RunState(
    run_id="r1",
    workflow="approbation_depense",
    org_unit="de/equipements",
    status=RunStatus.EN_ATTENTE,
    step="validation_humaine",
    outcome=None,
)


@pytest.mark.parametrize("decider", ["de/equipements", "de", ""])
def test_the_unit_and_its_ancestors_may_decide(decider: str) -> None:
    check_decision(WAITING, decider)


@pytest.mark.parametrize("decider", ["fr", "de/equipements-bis", "de/equipements/atelier"])
def test_another_unit_may_not_decide(decider: str) -> None:
    with pytest.raises(DecisionRefusedError, match="UO"):
        check_decision(WAITING, decider)


def test_a_finished_run_takes_no_decision() -> None:
    finished = RunState("r1", "w", "de", RunStatus.TERMINE, None, "approuve")

    with pytest.raises(DecisionRefusedError, match="attente"):
        check_decision(finished, "de")


def test_decisions_are_closed() -> None:
    assert {d.value for d in Decision} == {"approuve", "rejete"}


@pytest.mark.parametrize(
    ("workflow", "org_unit"), [("Approbation", "fr"), ("approbation", "../etc"), ("w", "FR")]
)
def test_run_request_identifiers_are_technical(workflow: str, org_unit: str) -> None:
    with pytest.raises(InvalidRunRequestError):
        RunRequest(workflow, org_unit, {})


def test_run_request_accepts_the_group() -> None:
    assert RunRequest("approbation_depense", "", {"montant": "1"}).org_unit == ""


# Règle de l'exemple : approbation d'une dépense


def test_amount_above_the_ceiling_needs_a_human() -> None:
    assert needs_human_approval(Decimal("2000.01"), Decimal(2000))
    assert not needs_human_approval(Decimal(2000), Decimal(2000))


@pytest.mark.parametrize(
    ("reference", "amount"),
    [
        ("F 118", "10"),
        ("", "10"),
        ("F-118", "0"),
        ("F-118", "-5"),
        ("F-118", "abc"),
        ("F-118", "NaN"),
        ("F-118", "1e400"),
    ],
)
def test_expense_request_is_validated(reference: str, amount: str) -> None:
    with pytest.raises(InvalidRunRequestError):
        ExpenseRequest.parse({"reference": reference, "montant": amount})


def test_expense_request_parses_its_inputs() -> None:
    request = ExpenseRequest.parse({"reference": "R-42", "montant": "3000.50"})

    assert (request.reference, request.amount) == ("R-42", Decimal("3000.50"))


def test_expense_request_requires_both_inputs() -> None:
    with pytest.raises(InvalidRunRequestError, match="montant"):
        ExpenseRequest.parse({"reference": "R-42"})

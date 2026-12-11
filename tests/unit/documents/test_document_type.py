"""Types de document : lecture de la configuration effective et règles du produit."""

from __future__ import annotations

from typing import Any

import pytest

from intendant.documents.domain.document_type import (
    Action,
    AutoLimits,
    Control,
    HumanReview,
    TypeProblem,
    read_document_types,
)
from intendant.shared_kernel.documents import CANONICAL_MODELS

pytestmark = pytest.mark.unit


def _type(**overrides: Any) -> dict[str, Any]:
    declared: dict[str, Any] = {
        "label": "Note de frais",
        "fields": {
            "type": "object",
            "required": ["montant_ttc"],
            "properties": {"montant_ttc": {"type": "string"}},
        },
        "controls": ["date_valide"],
        "human_review_always": ["changement_iban"],
        "auto_validate_threshold": 0.9,
        "max_auto_amount": 100,
        "action": "export_csv",
        "approval": [{"up_to": 500, "roles": ["manager_bu"]}, {"roles": ["daf_france"]}],
    }
    return declared | overrides


def _problems(**overrides: Any) -> list[tuple[str, str]]:
    return [(p.parameter, p.reason) for p in read_document_types({"frais": _type(**overrides)})[1]]


def test_reads_a_declared_type() -> None:
    [doc_type], problems = read_document_types({"note_de_frais": _type()})

    assert problems == ()
    assert doc_type.name == "note_de_frais"
    assert doc_type.label == "Note de frais"
    assert doc_type.controls == (Control.VALID_DATE,)
    assert doc_type.human_review_always == (HumanReview.IBAN_CHANGE,)
    assert doc_type.action is Action.CSV_EXPORT
    assert doc_type.canonical is None
    assert [(t.up_to, t.roles) for t in doc_type.approval] == [
        (500, ("manager_bu",)),
        (None, ("daf_france",)),
    ]


def test_types_are_sorted_by_name() -> None:
    types, _ = read_document_types({"b": _type(), "a": _type()})

    assert [t.name for t in types] == ["a", "b"]


def test_approvers_depend_on_the_amount() -> None:
    [doc_type], _ = read_document_types({"frais": _type()})

    assert doc_type.approvers_for(500) == ("manager_bu",)
    assert doc_type.approvers_for(500.01) == ("daf_france",)


def test_the_iban_change_rule_is_fixed() -> None:
    assert _problems(human_review_always=["fournisseur_inconnu"]) == [
        (
            "human_review_always",
            "un changement d'IBAN passe toujours par un humain (règle fixe du produit)",
        )
    ]


@pytest.mark.parametrize(
    ("approval", "reason"),
    [
        (
            [{"up_to": 1000, "roles": ["a"]}, {"up_to": 500, "roles": ["b"]}, {"roles": ["c"]}],
            "paliers par montant strictement croissant attendus",
        ),
        ([{"up_to": 1000, "roles": ["a"]}], "le dernier palier ne doit pas avoir de limite"),
        (
            [{"roles": ["a"]}, {"roles": ["b"]}],
            "seul le dernier palier peut être sans limite",
        ),
        ([], "au moins un palier est attendu"),
    ],
)
def test_approval_tiers_must_cover_every_amount(
    approval: list[dict[str, Any]], reason: str
) -> None:
    assert _problems(approval=approval) == [("approval", reason)]


def test_a_missing_parameter_is_named() -> None:
    declared = _type()
    del declared["fields"], declared["action"]

    problems = read_document_types({"frais": declared})[1]

    assert [(p.document_type, p.parameter, p.reason) for p in problems] == [
        ("frais", "action", "paramètre obligatoire manquant"),
        ("frais", "fields", "paramètre obligatoire manquant"),
    ]


def test_an_unknown_control_is_reported() -> None:
    assert _problems(controls=["verifier_tout"]) == [
        ("controls", f"contrôle inconnu 'verifier_tout', attendus {sorted(Control)}")
    ]


def test_a_canonical_type_declares_every_canonical_field() -> None:
    fields = {"type": "object", "required": ["numero"], "properties": {"numero": {}}}

    problems = _problems(canonical="facture", fields=fields)

    missing = sorted(CANONICAL_MODELS["facture"].required - {"numero"})
    assert problems == [("fields", f"champs du modèle canonique facture manquants : {missing}")]


def test_a_canonical_field_must_be_required() -> None:
    required = sorted(CANONICAL_MODELS["bon_de_commande"].required)
    fields = {
        "type": "object",
        "required": required[1:],
        "properties": {name: {} for name in required},
    }

    assert _problems(canonical="bon_de_commande", fields=fields) == [
        ("fields", f"champs du modèle canonique bon_de_commande non obligatoires : {required[:1]}")
    ]


def test_problem_is_printable() -> None:
    problem = TypeProblem("frais", "action", "paramètre obligatoire manquant")

    assert str(problem) == "frais.action : paramètre obligatoire manquant"


# Plafond et seuil globaux de l'UO : aucun type ne valide plus largement


def _limit_problems(limits: AutoLimits, **overrides: Any) -> list[tuple[str, str]]:
    found = read_document_types({"frais": _type(**overrides)}, limits)[1]
    return [(p.parameter, p.reason) for p in found]


def test_a_type_cannot_exceed_the_ceiling_of_its_org_unit() -> None:
    limits = AutoLimits(max_auto_amount=50, auto_validate_threshold=0.9)

    assert _limit_problems(limits, max_auto_amount=100) == [
        (
            "max_auto_amount",
            "100 dépasse le plafond de l'UO (products.documents.max_auto_amount : 50)",
        )
    ]


def test_a_type_cannot_go_below_the_threshold_of_its_org_unit() -> None:
    limits = AutoLimits(max_auto_amount=1000, auto_validate_threshold=0.95)

    assert _limit_problems(limits, auto_validate_threshold=0.9) == [
        (
            "auto_validate_threshold",
            "0.9 est sous le seuil de l'UO (products.documents.auto_validate_threshold : 0.95)",
        )
    ]


def test_a_type_within_the_limits_of_its_org_unit_is_valid() -> None:
    limits = AutoLimits(max_auto_amount=100, auto_validate_threshold=0.9)

    assert _limit_problems(limits) == []


def test_a_type_without_its_own_limits_uses_the_cautious_defaults() -> None:
    declared = _type()
    del declared["max_auto_amount"], declared["auto_validate_threshold"]

    assert _limit_problems(AutoLimits(max_auto_amount=0, auto_validate_threshold=1.0)) == [
        (
            "max_auto_amount",
            "100 dépasse le plafond de l'UO (products.documents.max_auto_amount : 0)",
        ),
        (
            "auto_validate_threshold",
            "0.9 est sous le seuil de l'UO (products.documents.auto_validate_threshold : 1.0)",
        ),
    ]
    assert read_document_types({"frais": declared}, AutoLimits(0, 1.0))[1] == ()

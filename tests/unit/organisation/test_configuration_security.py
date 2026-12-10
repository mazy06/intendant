"""« Le plus restrictif l'emporte » : une surcharge peut durcir, jamais assouplir."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from plateforme.organisation.domain.configuration import resolve_effective_configuration
from tests.builders.configuration import BASE, BU, ENTITE, GROUPE, layer, policy

pytestmark = pytest.mark.unit

AMOUNT = "products.documents.max_auto_amount"
THRESHOLD = "products.documents.auto_validate_threshold"
PII = "security.pii_masking"
BUDGET = "budgets.llm_monthly_eur"
POLICY = policy(
    **{AMOUNT: "plafond", THRESHOLD: "plancher", PII: "ensemble_croissant", BUDGET: "budget"}
)


def _resolve(*chain: object):  # type: ignore[no-untyped-def]
    return resolve_effective_configuration(layer(BASE), list(chain), POLICY)  # type: ignore[arg-type]


def _amount(source: str, value: object):  # type: ignore[no-untyped-def]
    return layer(source, products={"documents": {"max_auto_amount": value}})


def test_ceiling_can_be_lowered() -> None:
    result = _resolve(_amount(GROUPE, 5000), _amount(ENTITE, 2000))

    assert result.configuration.value(AMOUNT) == 2000
    assert result.violations == ()


def test_raising_a_ceiling_is_a_violation_naming_file_and_inherited_value() -> None:
    result = _resolve(_amount(GROUPE, 5000), _amount(BU, 8000))

    (violation,) = result.violations
    assert (violation.source, violation.path) == (BU, AMOUNT)
    assert "5000" in violation.reason
    assert result.configuration.value(AMOUNT) == 5000


def test_ceiling_equal_to_parent_is_allowed() -> None:
    assert _resolve(_amount(GROUPE, 5000), _amount(BU, 5000)).violations == ()


def test_raising_a_ceiling_set_by_an_intermediate_level_is_a_violation() -> None:
    result = _resolve(_amount(GROUPE, 5000), _amount(ENTITE, 2000), _amount(BU, 3000))

    assert [(v.source, v.path) for v in result.violations] == [(BU, AMOUNT)]


def test_non_numeric_ceiling_is_a_violation() -> None:
    result = _resolve(_amount(GROUPE, 5000), _amount(BU, "illimité"))

    assert [(v.source, v.path) for v in result.violations] == [(BU, AMOUNT)]


def test_lowering_a_floor_is_a_violation() -> None:
    result = _resolve(
        layer(GROUPE, products={"documents": {"auto_validate_threshold": 0.95}}),
        layer(BU, products={"documents": {"auto_validate_threshold": 0.90}}),
    )

    assert [(v.source, v.path) for v in result.violations] == [(BU, THRESHOLD)]


def test_security_list_can_grow() -> None:
    result = _resolve(
        layer(GROUPE, security={"pii_masking": ["iban", "email"]}),
        layer(BU, security={"pii_masking": ["steuer_id"]}),
    )

    assert result.configuration.value(PII) == ["iban", "email", "steuer_id"]
    assert result.violations == ()


def test_security_list_cannot_lose_an_item_through_replace() -> None:
    result = _resolve(
        layer(GROUPE, security={"pii_masking": ["iban", "email"]}),
        layer(BU, security={"pii_masking": {"$replace": ["iban"]}}),
    )

    (violation,) = result.violations
    assert (violation.source, violation.path) == (BU, PII)
    assert "email" in violation.reason


def test_security_list_replace_that_keeps_every_item_is_allowed() -> None:
    result = _resolve(
        layer(GROUPE, security={"pii_masking": ["iban"]}),
        layer(BU, security={"pii_masking": {"$replace": ["iban", "email"]}}),
    )

    assert result.violations == ()


def test_child_budget_above_parent_is_a_violation() -> None:
    result = _resolve(
        layer(GROUPE, budgets={"llm_monthly_eur": 1000}),
        layer(ENTITE, budgets={"llm_monthly_eur": 1500}),
    )

    assert [(v.source, v.path) for v in result.violations] == [(ENTITE, BUDGET)]


def test_boolean_is_not_accepted_as_an_amount() -> None:
    result = _resolve(_amount(GROUPE, 5000), _amount(BU, True))

    assert [(v.source, v.path) for v in result.violations] == [(BU, AMOUNT)]


@given(st.lists(st.integers(min_value=0, max_value=10**6), min_size=1, max_size=6))
def test_accepted_ceiling_chain_always_yields_the_minimum(amounts: list[int]) -> None:
    sources = [GROUPE] + [f"overlays/niveau-{i}.yaml" for i in range(1, len(amounts))]
    result = _resolve(*(_amount(s, a) for s, a in zip(sources, amounts, strict=True)))

    assert result.violations or result.configuration.value(AMOUNT) == min(amounts)
    assert result.configuration.value(AMOUNT) <= amounts[0]  # type: ignore[operator]


@given(
    st.lists(
        st.lists(st.sampled_from(["iban", "email", "telephone", "steuer_id"]), max_size=4),
        min_size=1,
        max_size=5,
    )
)
def test_security_list_contains_every_level_items(levels: list[list[str]]) -> None:
    sources = [GROUPE] + [f"overlays/niveau-{i}.yaml" for i in range(1, len(levels))]
    result = _resolve(
        *(
            layer(s, security={"pii_masking": items})
            for s, items in zip(sources, levels, strict=True)
        )
    )

    effective = result.configuration.value(PII)
    assert all(item in effective for items in levels for item in items)  # type: ignore[operator]


# Failles relevées par la revue de sécurité du commit 95d6cab.


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_non_finite_ceiling_is_a_violation(value: float) -> None:
    result = _resolve(_amount(GROUPE, 5000), _amount(BU, value))

    assert [(v.source, v.path) for v in result.violations] == [(BU, AMOUNT)]
    assert result.configuration.value(AMOUNT) == 5000


def test_overlay_cannot_loosen_a_product_default_the_group_did_not_override() -> None:
    result = resolve_effective_configuration(
        layer(BASE, products={"documents": {"max_auto_amount": 0}}),
        [layer(GROUPE), layer(BU, products={"documents": {"max_auto_amount": 1_000_000}})],
        POLICY,
    )

    assert [(v.source, v.path) for v in result.violations] == [(BU, AMOUNT)]
    assert result.configuration.value(AMOUNT) == 0


def test_lock_on_a_section_covers_every_value_under_it() -> None:
    result = resolve_effective_configuration(
        layer(BASE),
        [
            layer(GROUPE, security={"audit": True, "retention_days": 30}, locked=["security"]),
            layer(BU, security={"retention_days": 10}),
        ],
        POLICY,
    )

    assert [(v.source, v.path) for v in result.violations] == [(BU, "security.retention_days")]


def test_lock_forbids_adding_a_new_value_under_a_locked_section() -> None:
    result = resolve_effective_configuration(
        layer(BASE),
        [
            layer(GROUPE, security={"audit": True}, locked=["security"]),
            layer(BU, security={"debug_logs": True}),
        ],
        POLICY,
    )

    assert [(v.source, v.path) for v in result.violations] == [(BU, "security.debug_logs")]

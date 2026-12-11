"""Domaine de la passerelle LLM : catalogue, routage, coût et budgets hiérarchiques."""

from __future__ import annotations

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from intendant.socle.llm.domain.gateway import (
    BudgetExceededError,
    ModelSpec,
    RoutingRefusedError,
    UnitLlmPolicy,
    check_budgets,
    estimate_tokens,
    price_ceiling,
    route,
    subtree_spent,
    token_upper_bound,
)

pytestmark = pytest.mark.unit

SONNET = ModelSpec(
    id="claude-sonnet-5-5",
    provider="anthropic",
    provider_model="claude-sonnet-5-5",
    hosting="anthropic",
    input_eur_per_mtok=Decimal("2"),
    output_eur_per_mtok=Decimal("10"),
)


def _policy(sensitive: str | None = None) -> UnitLlmPolicy:
    return UnitLlmPolicy(
        org_unit="fr/services",
        default_model="claude-sonnet-5-5",
        sensitive_model=sensitive,
        budgets=(("", Decimal(1000)), ("fr", Decimal(400)), ("fr/services", Decimal(200))),
    )


# Routage


def test_ordinary_task_uses_the_default_model() -> None:
    assert route(_policy("local/de"), sensitive=False) == "claude-sonnet-5-5"


def test_sensitive_task_uses_the_imposed_model() -> None:
    assert route(_policy("local/de"), sensitive=True) == "local/de"


def test_sensitive_task_without_imposed_model_is_refused() -> None:
    """Pas de repli silencieux vers le modèle par défaut : la donnée sortirait de sa zone."""
    with pytest.raises(RoutingRefusedError, match=r"llm\.sensitive_tasks"):
        route(_policy(None), sensitive=True)


# Coût


def test_cost_is_priced_per_million_tokens() -> None:
    assert SONNET.cost(1_000_000, 100_000) == Decimal("3.000000")
    assert SONNET.cost(1000, 500) == Decimal("0.007000")


def test_cost_is_rounded_to_the_micro_euro() -> None:
    assert SONNET.cost(1, 0) == Decimal("0.000002")


@pytest.mark.parametrize(("text", "tokens"), [("", 0), ("abcd", 1), ("abcde", 2), ("é" * 8, 2)])
def test_token_estimate_is_one_per_four_characters_rounded_up(text: str, tokens: int) -> None:
    assert estimate_tokens(text) == tokens


def test_negative_prices_are_rejected() -> None:
    with pytest.raises(ValueError, match="prix"):
        ModelSpec("m", "anthropic", "m", "x", Decimal(-1), Decimal(1))


# Budgets


def test_subtree_spending_includes_descendants_only() -> None:
    spent = {
        "fr/services": Decimal(150),
        "fr/services/compta": Decimal(10),
        "fr/equipements": Decimal(30),
        "fr-bis": Decimal(1000),
        "de": Decimal(5),
    }

    assert subtree_spent(spent, "fr/services") == Decimal(160)
    assert subtree_spent(spent, "fr") == Decimal(190)
    assert subtree_spent(spent, "") == Decimal(1195)


def test_call_within_every_budget_passes() -> None:
    check_budgets(_policy(), {"fr/services": Decimal(100)}, Decimal(50))


def test_call_exceeding_the_unit_budget_names_the_unit() -> None:
    with pytest.raises(BudgetExceededError, match="fr/services") as error:
        check_budgets(_policy(), {"fr/services": Decimal("199.99")}, Decimal("0.02"))

    assert error.value.org_unit == "fr/services"


def test_sibling_spending_counts_against_the_parent_budget() -> None:
    with pytest.raises(BudgetExceededError) as error:
        check_budgets(_policy(), {"fr/equipements": Decimal(395)}, Decimal(10))

    assert error.value.org_unit == "fr"


def test_reaching_the_budget_exactly_is_allowed() -> None:
    check_budgets(_policy(), {"fr/services": Decimal(150)}, Decimal(50))


def test_zero_budget_refuses_any_paid_call() -> None:
    policy = UnitLlmPolicy("x", "m", None, (("", Decimal(0)), ("x", Decimal(0))))

    with pytest.raises(BudgetExceededError):
        check_budgets(policy, {}, Decimal("0.000001"))
    check_budgets(policy, {}, Decimal(0))


@given(
    st.decimals(min_value=0, max_value=1000, places=6),
    st.decimals(min_value=0, max_value=1000, places=6),
)
def test_budget_check_agrees_with_the_arithmetic(spent: Decimal, amount: Decimal) -> None:
    within = spent + amount <= Decimal(200)
    try:
        check_budgets(_policy(), {"fr/services": spent}, amount)
    except BudgetExceededError:
        assert not within
    else:
        assert within


@pytest.mark.parametrize(("text", "bound"), [("", 0), ("abcd", 4), ("é", 2), ("日本", 6)])
def test_token_upper_bound_is_the_utf8_size(text: str, bound: int) -> None:
    assert token_upper_bound(text) == bound


def test_price_ceiling_takes_the_highest_price_of_each_kind() -> None:
    cheap_out = ModelSpec("a", "anthropic", "a", "x", Decimal(5), Decimal(1))
    cheap_in = ModelSpec("b", "anthropic", "b", "x", Decimal(1), Decimal(9))

    ceiling = price_ceiling(SONNET, (cheap_out, cheap_in))

    assert (ceiling.input_eur_per_mtok, ceiling.output_eur_per_mtok) == (Decimal(5), Decimal(10))
    assert ceiling.id == "claude-sonnet-5-5"


def test_price_ceiling_of_a_lone_model_is_the_model() -> None:
    assert price_ceiling(SONNET, ()) == SONNET

"""Règles de la passerelle LLM : catalogue de modèles, routage, coût et budgets par UO.

Les montants sont des `Decimal` en euros, arrondis au micro-euro. Une UO est désignée par son
chemin (`""` pour le groupe) ; ses ancêtres portent chacun un budget mensuel, et les dépenses
d'une UO comptent dans le budget de chacun de ses ancêtres.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from decimal import ROUND_HALF_UP, Decimal

MICRO_EURO = Decimal("0.000001")
_PER_MILLION = Decimal(1_000_000)
# Estimation avant envoi : environ 4 caractères par jeton pour les langues européennes.
_CHARS_PER_TOKEN = 4


class LlmError(Exception):
    """Base des erreurs de la passerelle LLM."""


class RoutingRefusedError(LlmError):
    """Aucun modèle n'est autorisé pour cette tâche dans cette UO : rien n'est envoyé."""


class BudgetExceededError(LlmError):
    """L'appel dépasserait le budget mensuel d'une UO (ou d'un de ses ancêtres)."""

    def __init__(self, org_unit: str, budget: Decimal) -> None:
        self.org_unit = org_unit
        self.budget = budget
        label = org_unit or "groupe"
        super().__init__(f"budget mensuel de {label} ({budget} €) dépassé")


class UnknownModelError(LlmError):
    """Le modèle configuré pour l'UO est absent du catalogue."""


@dataclass(frozen=True, slots=True)
class ModelSpec:
    """Modèle du catalogue : où il est servi et ce qu'il coûte, en euros par million de jetons."""

    id: str
    provider: str
    provider_model: str
    hosting: str
    input_eur_per_mtok: Decimal
    output_eur_per_mtok: Decimal

    def __post_init__(self) -> None:
        if self.input_eur_per_mtok < 0 or self.output_eur_per_mtok < 0:
            raise ValueError(f"{self.id} : prix négatif")

    def cost(self, input_tokens: int, output_tokens: int) -> Decimal:
        raw = (
            Decimal(input_tokens) * self.input_eur_per_mtok
            + Decimal(output_tokens) * self.output_eur_per_mtok
        ) / _PER_MILLION
        return raw.quantize(MICRO_EURO, rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class UnitLlmPolicy:
    """Ce que la configuration effective de l'UO impose à la passerelle.

    `budgets` : budget mensuel de chaque niveau, du groupe (`""`) jusqu'à l'UO elle-même.
    """

    org_unit: str
    default_model: str
    sensitive_model: str | None
    budgets: tuple[tuple[str, Decimal], ...]


def route(policy: UnitLlmPolicy, *, sensitive: bool) -> str:
    """Modèle à appeler. Une tâche sensible n'a pas de repli vers le modèle par défaut."""
    if not sensitive:
        return policy.default_model
    if policy.sensitive_model is None:
        label = policy.org_unit or "groupe"
        raise RoutingRefusedError(
            f"tâche sensible refusée pour {label} : aucun modèle imposé (llm.sensitive_tasks)"
        )
    return policy.sensitive_model


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / _CHARS_PER_TOKEN)


def token_upper_bound(text: str) -> int:
    """Borne haute du nombre de jetons d'un texte : un jeton fait au moins un octet UTF-8.

    Sert à la réservation, qui ne doit jamais sous-estimer : l'estimation à 4 caractères par
    jeton peut être deux à quatre fois trop basse (chiffres, code, langues non latines).
    """
    return len(text.encode("utf-8"))


def price_ceiling(model: ModelSpec, fallbacks: Iterable[ModelSpec]) -> ModelSpec:
    """`model` aux prix les plus hauts (entrée, sortie) parmi lui et les modèles de repli."""
    candidates = (model, *fallbacks)
    return replace(
        model,
        input_eur_per_mtok=max(m.input_eur_per_mtok for m in candidates),
        output_eur_per_mtok=max(m.output_eur_per_mtok for m in candidates),
    )


def subtree_spent(spent_by_unit: Mapping[str, Decimal], org_unit: str) -> Decimal:
    """Dépenses de l'UO et de ses descendants. O(U) pour U UO ayant dépensé."""
    prefix = f"{org_unit}/"
    return sum(
        (
            amount
            for unit, amount in spent_by_unit.items()
            if not org_unit or unit == org_unit or unit.startswith(prefix)
        ),
        Decimal(0),
    )


def check_budgets(
    policy: UnitLlmPolicy, spent_by_unit: Mapping[str, Decimal], amount: Decimal
) -> None:
    """Lève `BudgetExceededError` pour le niveau le plus bas dont le budget serait dépassé.

    Complexité : O(P x U) pour P niveaux dans la lignée et U UO ayant dépensé ce mois-ci.
    """
    # Dans une lignée, un ancêtre est un préfixe : le chemin le plus long est le plus profond.
    for org_unit, budget in sorted(policy.budgets, key=lambda b: len(b[0]), reverse=True):
        if subtree_spent(spent_by_unit, org_unit) + amount > budget:
            raise BudgetExceededError(org_unit, budget)

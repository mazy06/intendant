"""Ports de la passerelle LLM."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractContextManager
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from intendant.socle.llm.domain.gateway import ModelSpec, UnitLlmPolicy
from intendant.socle.llm.domain.prompt import Prompt, ProviderAnswer


class LlmProvider(Protocol):
    """Fournisseur de modèles. Ne journalise jamais le prompt ni la réponse."""

    def complete(self, model: ModelSpec, prompt: Prompt, max_output_tokens: int) -> ProviderAnswer:
        """Lève `ProviderError` (indisponible, refus du modèle, réponse inexploitable)."""
        ...


class LlmPolicySource(Protocol):
    """Règles LLM de la configuration effective d'une UO (modèles, budgets de la lignée)."""

    def policy_for(self, org_unit: str) -> UnitLlmPolicy:
        """Lève `PolicyUnavailableError` si l'UO est inconnue ou le pack inutilisable."""
        ...


class ModelCatalog(Protocol):
    def get(self, model_id: str) -> ModelSpec:
        """Lève `UnknownModelError` si le modèle n'est pas au catalogue."""
        ...

    def ceiling_for(self, model: ModelSpec) -> ModelSpec:
        """Prix les plus hauts auxquels un appel à `model` peut être facturé, repli du
        fournisseur compris : c'est le prix de la réservation."""
        ...


class CostLedger(Protocol):
    """Registre des coûts par UO, produit et acteur, mois par mois.

    `reserve` et `settle` sont atomiques vis-à-vis des appels concurrents : deux appels ne
    peuvent pas consommer ensemble le même reste de budget.
    """

    def reserve(
        self, policy: UnitLlmPolicy, product: str, actor: str, amount: Decimal, at: datetime
    ) -> str:
        """Réserve `amount` dans le mois de `at` après contrôle des budgets de la lignée.

        Lève `BudgetExceededError` sans rien écrire si un budget serait dépassé.
        """
        ...

    def settle(self, reservation: str, amount: Decimal) -> None:
        """Remplace le montant réservé par le coût réel (0 si l'appel a échoué)."""
        ...

    def spent(self, month: str) -> Mapping[str, Decimal]:
        """Dépenses du mois (`AAAA-MM`) par UO, réservations ouvertes comprises."""
        ...


class LlmAudit(Protocol):
    """Journal d'audit. Lève une erreur si l'événement ne peut pas être écrit."""

    def for_product(self, product: str) -> LlmAudit:
        """Le même journal, pour les événements du produit appelant."""
        ...

    def record(
        self,
        action: str,
        org_unit: str,
        *,
        outcome: str,
        details: Mapping[str, int] | None = None,
        resource: str = "",
    ) -> None: ...


class LlmTracer(Protocol):
    def span(
        self,
        name: str,
        org_unit: str,
        product: str | None = None,
        attributes: Mapping[str, str] | None = None,
    ) -> AbstractContextManager[None]: ...


class Clock(Protocol):
    def now(self) -> datetime: ...

"""Faux adaptateurs de la passerelle LLM : aucun appel réel en test."""

from __future__ import annotations

import itertools
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from intendant.socle.llm.application.errors import PolicyUnavailableError, ProviderError
from intendant.socle.llm.domain.gateway import (
    ModelSpec,
    UnitLlmPolicy,
    UnknownModelError,
    check_budgets,
    price_ceiling,
)
from intendant.socle.llm.domain.prompt import Prompt, ProviderAnswer


class ScriptedProvider:
    """Répond toujours la même chose, ou échoue ; garde la liste des modèles appelés."""

    def __init__(
        self, input_tokens: int = 1000, output_tokens: int = 500, *, failing: bool = False
    ) -> None:
        self.calls: list[tuple[str, Prompt, int]] = []
        self._answer = ProviderAnswer("Réponse simulée.", input_tokens, output_tokens)
        self._failing = failing

    def complete(self, model: ModelSpec, prompt: Prompt, max_output_tokens: int) -> ProviderAnswer:
        self.calls.append((model.id, prompt, max_output_tokens))
        if self._failing:
            raise ProviderError(f"{model.id} : fournisseur indisponible")
        return self._answer


class FixedPolicySource:
    def __init__(self, policies: Mapping[str, UnitLlmPolicy]) -> None:
        self._policies = dict(policies)

    def policy_for(self, org_unit: str) -> UnitLlmPolicy:
        try:
            return self._policies[org_unit]
        except KeyError:
            raise PolicyUnavailableError(f"UO inconnue : {org_unit}") from None


class FixedCatalog:
    def __init__(self, *models: ModelSpec) -> None:
        self._models = {m.id: m for m in models}

    def get(self, model_id: str) -> ModelSpec:
        try:
            return self._models[model_id]
        except KeyError:
            raise UnknownModelError(f"modèle absent du catalogue : {model_id}") from None

    def ceiling_for(self, model: ModelSpec) -> ModelSpec:
        """Le repli peut répondre avec n'importe quel modèle du même fournisseur."""
        peers = tuple(m for m in self._models.values() if m.provider == model.provider)
        return price_ceiling(model, peers)


@dataclass
class _Line:
    org_unit: str
    product: str
    actor: str
    month: str
    amount: Decimal
    settled: bool = False


class InMemoryCostLedger:
    def __init__(self) -> None:
        self.lines: dict[str, _Line] = {}
        self._ids = itertools.count(1)

    def reserve(
        self, policy: UnitLlmPolicy, product: str, actor: str, amount: Decimal, at: datetime
    ) -> str:
        month = at.strftime("%Y-%m")
        check_budgets(policy, self.spent(month), amount)
        reservation = f"r{next(self._ids)}"
        self.lines[reservation] = _Line(policy.org_unit, product, actor, month, amount)
        return reservation

    def settle(self, reservation: str, amount: Decimal) -> None:
        line = self.lines[reservation]
        line.amount, line.settled = amount, True

    def spent(self, month: str) -> Mapping[str, Decimal]:
        totals: dict[str, Decimal] = {}
        for line in self.lines.values():
            if line.month == month:
                totals[line.org_unit] = totals.get(line.org_unit, Decimal(0)) + line.amount
        return totals


@dataclass
class RecordingLlmTracer:
    spans: list[tuple[str, str, str | None, dict[str, str]]] = field(default_factory=list)

    @contextmanager
    def span(
        self,
        name: str,
        org_unit: str,
        product: str | None = None,
        attributes: Mapping[str, str] | None = None,
    ) -> Iterator[None]:
        self.spans.append((name, org_unit, product, dict(attributes or {})))
        yield

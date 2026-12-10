"""Cas d'usage : un appel LLM routé, plafonné, imputé, tracé et audité."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from morphic.socle.llm.application.errors import ProviderError
from morphic.socle.llm.application.ports import (
    Clock,
    CostLedger,
    LlmAudit,
    LlmPolicySource,
    LlmProvider,
    LlmTracer,
    ModelCatalog,
)
from morphic.socle.llm.domain.gateway import (
    MICRO_EURO,
    BudgetExceededError,
    ModelSpec,
    RoutingRefusedError,
    UnknownModelError,
    estimate_tokens,
    route,
)
from morphic.socle.llm.domain.prompt import Prompt

ACTION = "llm.complete"
DEFAULT_MAX_OUTPUT_TOKENS = 16_000
_IDENTIFIER = re.compile(r"[a-z][a-z0-9_]*")


@dataclass(frozen=True, slots=True)
class CompletionRequest:
    org_unit: str
    product: str
    task: str
    prompt: Prompt
    sensitive: bool = False
    max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS

    def __post_init__(self) -> None:
        for name, value in (("product", self.product), ("task", self.task)):
            if not _IDENTIFIER.fullmatch(value):
                raise ValueError(f"{name} : identifiant technique attendu")
        if self.max_output_tokens < 1:
            raise ValueError("max_output_tokens : au moins 1")


@dataclass(frozen=True, slots=True)
class Completion:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_eur: Decimal


@dataclass(frozen=True, slots=True)
class LlmGateway:
    """Seul chemin vers un modèle : routage, budget, appel, imputation, trace et audit.

    Ordre : règles de l'UO → routage → réservation du coût estimé (refus avant envoi) →
    appel → coût réel. Chaque issue, refus compris, écrit un événement d'audit sans le prompt.
    """

    policies: LlmPolicySource
    catalog: ModelCatalog
    provider: LlmProvider
    ledger: CostLedger
    audit: LlmAudit
    tracer: LlmTracer
    clock: Clock
    actor: str

    def complete(self, request: CompletionRequest) -> Completion:
        with self.tracer.span(
            ACTION, request.org_unit, request.product, {"morphic.task": request.task}
        ):
            policy = self.policies.policy_for(request.org_unit)
            try:
                model = self.catalog.get(route(policy, sensitive=request.sensitive))
            except RoutingRefusedError:
                self._audit(request, "refuse_routage")
                raise
            estimated_in = estimate_tokens(request.prompt.instructions + request.prompt.data)
            estimate = model.cost(estimated_in, request.max_output_tokens)
            try:
                reservation = self.ledger.reserve(
                    policy, request.product, self.actor, estimate, self.clock.now()
                )
            except BudgetExceededError:
                self._audit(request, "refuse_budget", model=model.id)
                raise
            try:
                answer = self.provider.complete(model, request.prompt, request.max_output_tokens)
            except ProviderError:
                self.ledger.settle(reservation, Decimal(0))
                self._audit(request, "echec_fournisseur", model=model.id)
                raise
            cost = self._pricing(model, answer.served_model).cost(
                answer.input_tokens, answer.output_tokens
            )
            self.ledger.settle(reservation, cost)
            self._audit(
                request,
                "accepte",
                model=model.id,
                details={
                    "jetons_entree": answer.input_tokens,
                    "jetons_sortie": answer.output_tokens,
                    "cout_micro_eur": int(cost / MICRO_EURO),
                },
            )
            return Completion(
                answer.text, model.id, answer.input_tokens, answer.output_tokens, cost
            )

    def _pricing(self, requested: ModelSpec, served: str | None) -> ModelSpec:
        """Prix du modèle qui a répondu s'il est au catalogue, sinon du modèle demandé."""
        if served is None or served == requested.provider_model:
            return requested
        try:
            return self.catalog.get(served)
        except UnknownModelError:
            return requested

    def _audit(
        self,
        request: CompletionRequest,
        outcome: str,
        *,
        model: str = "",
        details: Mapping[str, int] | None = None,
    ) -> None:
        self.audit.for_product(request.product).record(
            ACTION, request.org_unit, outcome=outcome, details=details, resource=model
        )


@dataclass(frozen=True, slots=True)
class MonthlySpending:
    """Dépenses LLM d'un mois (`AAAA-MM`) par UO, réservations en cours comprises."""

    ledger: CostLedger

    def execute(self, month: str) -> Mapping[str, Decimal]:
        return self.ledger.spent(month)

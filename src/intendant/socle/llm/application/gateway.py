"""Cas d'usage : un appel LLM routé, plafonné, imputé, tracé et audité."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal

from intendant.socle.llm.application.errors import ProviderError, UnconfirmedProviderUsageError
from intendant.socle.llm.application.ports import (
    Clock,
    CostLedger,
    LlmAudit,
    LlmPolicySource,
    LlmProvider,
    LlmTracer,
    ModelCatalog,
)
from intendant.socle.llm.domain.gateway import (
    MICRO_EURO,
    BudgetExceededError,
    LlmError,
    ModelSpec,
    RoutingRefusedError,
    UnknownModelError,
    route,
    token_upper_bound,
)
from intendant.socle.llm.domain.prompt import Prompt, ProviderAnswer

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


class CompletionPausedError(LlmError):
    """Traitement suspendu par la gouvernance, à reprendre après réactivation."""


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
    paused: Callable[[CompletionRequest], bool] | None = None

    def complete(self, request: CompletionRequest) -> Completion:
        with self.tracer.span(
            ACTION, request.org_unit, request.product, {"intendant.task": request.task}
        ):
            self._require_active(request)
            policy = self.policies.policy_for(request.org_unit)
            try:
                model = self.catalog.get(route(policy, sensitive=request.sensitive))
            except RoutingRefusedError:
                self._audit(request, "refuse_routage")
                raise
            ceiling = self.catalog.ceiling_for(model)
            # Pire cas : prix du repli le plus cher, entrée bornée par sa taille en octets,
            # sortie au maximum demandé.
            prompt_text = request.prompt.instructions + request.prompt.data
            reserved = ceiling.cost(token_upper_bound(prompt_text), request.max_output_tokens)
            try:
                reservation = self.ledger.reserve(
                    policy, request.product, self.actor, reserved, self.clock.now()
                )
            except BudgetExceededError:
                self._audit(request, "refuse_budget", model=model.id)
                raise
            try:
                answer = self.provider.complete(model, request.prompt, request.max_output_tokens)
            except UnconfirmedProviderUsageError:
                self._audit(request, "cout_non_confirme", model=model.id)
                raise
            except ProviderError:
                self.ledger.settle(reservation, Decimal(0))
                self._audit(request, "echec_fournisseur", model=model.id)
                raise
            cost = self._record_usage(request, model, ceiling, reserved, reservation, answer)
            if answer.refused:
                raise ProviderError(f"{model.id} : réponse refusée")
            return Completion(
                answer.text, model.id, answer.input_tokens, answer.output_tokens, cost
            )

    def _record_usage(  # noqa: PLR0913, PLR0917 (données de la réservation et réponse corrélées)
        self,
        request: CompletionRequest,
        model: ModelSpec,
        ceiling: ModelSpec,
        reserved: Decimal,
        reservation: str,
        answer: ProviderAnswer,
    ) -> Decimal:
        cost = self._pricing(model, ceiling, answer.served_model).cost(
            answer.input_tokens, answer.output_tokens
        )
        # Toujours le coût réel, même au-delà de la réservation : le registre reste juste
        # et les appels suivants sont refusés tant que le budget est dépassé.
        self.ledger.settle(reservation, cost)
        overrun = max(cost - reserved, Decimal(0))
        details = {
            "jetons_entree": answer.input_tokens,
            "jetons_sortie": answer.output_tokens,
            "cout_micro_eur": int(cost / MICRO_EURO),
        }
        if overrun:
            details["depassement_micro_eur"] = int(overrun / MICRO_EURO)
        outcome = (
            "refuse_fournisseur"
            if answer.refused
            else ("accepte_hors_reservation" if overrun else "accepte")
        )
        self._audit(request, outcome, model=model.id, details=details)
        return cost

    def _require_active(self, request: CompletionRequest) -> None:
        if self.paused is not None and self.paused(request):
            self._audit(request, "refuse_arret")
            raise CompletionPausedError("arret_gouvernance")

    def _pricing(self, requested: ModelSpec, ceiling: ModelSpec, served: str | None) -> ModelSpec:
        """Prix du modèle qui a répondu ; s'il est hors catalogue, le prix plafond."""
        if served is None or served == requested.provider_model:
            return requested
        try:
            return self.catalog.get(served)
        except UnknownModelError:
            return ceiling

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

"""Ports de l'orchestration."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractContextManager
from decimal import Decimal
from typing import Protocol

from intendant.socle.orchestration.domain.run import Decision, RunRequest, RunState


class WorkflowRunner(Protocol):
    """Exécute les traitements et persiste leur état à chaque étape (reprise après panne)."""

    def start(self, run_id: str, request: RunRequest) -> RunState:
        """Lance jusqu'à la fin ou jusqu'à la première pause.

        Lève `InvalidRunRequestError` (traitement inconnu, entrées invalides) avant toute étape.
        """
        ...

    def resume(self, run_id: str, decision: Decision) -> RunState:
        """Reprend un traitement en pause avec la décision humaine.

        Lève `UnknownRunError` ou `DecisionRefusedError` (traitement non en attente).
        """
        ...

    def state(self, run_id: str) -> RunState:
        """Lève `UnknownRunError` si aucun traitement ne porte cet identifiant."""
        ...


class ApprovalPolicySource(Protocol):
    def ceiling_for(self, org_unit: str) -> Decimal:
        """Plafond d'approbation automatique de l'UO. Lève `PolicyUnavailableError`."""
        ...


class OrchestrationAudit(Protocol):
    """Journal d'audit. Lève une erreur si l'événement ne peut pas être écrit."""

    def record(
        self,
        action: str,
        org_unit: str,
        *,
        outcome: str,
        details: Mapping[str, int] | None = None,
        resource: str = "",
    ) -> None: ...


class OrchestrationTracer(Protocol):
    def span(
        self,
        name: str,
        org_unit: str,
        product: str | None = None,
        attributes: Mapping[str, str] | None = None,
    ) -> AbstractContextManager[None]: ...


class RunIds(Protocol):
    def new(self, workflow: str) -> str:
        """Identifiant unique d'un nouveau traitement, aussi identifiant du fil persisté."""
        ...

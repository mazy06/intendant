"""Cas d'usage : lancer, reprendre et consulter un traitement ; journaliser ses étapes."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass
from hashlib import sha256
from types import TracebackType
from typing import Any

from intendant.socle.orchestration.application.ports import (
    OrchestrationAudit,
    OrchestrationTracer,
    RunIds,
    WorkflowRunner,
)
from intendant.socle.orchestration.domain.run import (
    Decision,
    DecisionRefusedError,
    InvalidRunRequestError,
    OrchestrationError,
    RunInspection,
    RunRequest,
    RunState,
    UnknownRunError,
    check_decision,
)

START_ACTION = "workflow.start"
RESUME_ACTION = "workflow.resume"
STEP_ACTION = "workflow.step"


@dataclass(frozen=True, slots=True)
class StepJournal:
    """Trace et audite chaque étape d'un traitement, avec son UO.

    Utilisé par les nœuds des graphes : une étape est auditée quand elle se termine.
    """

    audit: OrchestrationAudit
    tracer: OrchestrationTracer

    def step(
        self, run_id: str, workflow: str, org_unit: str, name: str, outcome: str = "termine"
    ) -> AbstractContextManager[None]:
        return _Step(self, run_id, workflow, org_unit, name, outcome)


class _Step:
    """Une étape en cours : tracée du début à la fin, auditée seulement si elle réussit.

    Une étape interrompue (pause humaine) ou en erreur n'est pas auditée comme terminée.
    """

    def __init__(  # noqa: PLR0913, PLR0917 (identifiants de l'étape, transmis tels quels)
        self,
        journal: StepJournal,
        run_id: str,
        workflow: str,
        org_unit: str,
        name: str,
        outcome: str,
    ) -> None:
        self._journal = journal
        self._resource = f"{run_id}/{name}"
        self._org_unit = org_unit
        self._outcome = outcome
        attributes = {"intendant.workflow": workflow, "intendant.step": name}
        self._span = journal.tracer.span(STEP_ACTION, org_unit, attributes=attributes)

    def __enter__(self) -> None:
        self._span.__enter__()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._span.__exit__(exc_type, exc, traceback)
        if exc_type is None:
            self._journal.audit.record(
                STEP_ACTION, self._org_unit, outcome=self._outcome, resource=self._resource
            )


@dataclass(frozen=True, slots=True)
class StartWorkflow:
    runner: WorkflowRunner
    ids: RunIds
    audit: OrchestrationAudit
    tracer: OrchestrationTracer
    lock: Callable[[str], AbstractContextManager[None]] | None = None

    def execute(self, request: RunRequest, *, dedupe_key: str | None = None) -> RunState:
        if dedupe_key is None:
            return self._start(request, self.ids.new(request.workflow))
        if self.lock is None:
            raise InvalidRunRequestError("démarrage idempotent sans verrou de traitement")
        key = sha256(f"{request.workflow}:{request.org_unit}:{dedupe_key}".encode()).hexdigest()[
            :32
        ]
        run_id = f"{request.workflow}-{key}"
        with self.lock(run_id):
            try:
                return self.runner.state(run_id)
            except UnknownRunError:
                return self._start(request, run_id)

    def _start(self, request: RunRequest, run_id: str) -> RunState:
        with self.tracer.span(
            START_ACTION, request.org_unit, attributes={"intendant.workflow": request.workflow}
        ):
            try:
                state = self.runner.start(run_id, request)
            except OrchestrationError:
                self.audit.record(START_ACTION, request.org_unit, outcome="refuse", resource=run_id)
                raise
            self.audit.record(
                START_ACTION, request.org_unit, outcome=state.status.value, resource=run_id
            )
            return state


@dataclass(frozen=True, slots=True)
class ResumeWorkflow:
    """La décision vient de l'UO du traitement ou d'un de ses ancêtres, et d'elle seule."""

    runner: WorkflowRunner
    audit: OrchestrationAudit
    tracer: OrchestrationTracer

    def execute(self, run_id: str, decider_unit: str, decision: Decision) -> RunState:
        with self.tracer.span(RESUME_ACTION, decider_unit):
            current = self.runner.state(run_id)
            try:
                check_decision(current, decider_unit)
            except DecisionRefusedError:
                self.audit.record(RESUME_ACTION, decider_unit, outcome="refuse", resource=run_id)
                raise
            # La décision est auditée avant la reprise : une reprise sans trace est impossible.
            self.audit.record(
                RESUME_ACTION, current.org_unit, outcome=decision.value, resource=run_id
            )
            return self.runner.resume(run_id, decision)


@dataclass(frozen=True, slots=True)
class GetRun:
    runner: WorkflowRunner

    def execute(self, run_id: str) -> RunState:
        return self.runner.state(run_id)


@dataclass(frozen=True, slots=True)
class WorkflowServices:
    """Cas d'usage câblés sur une base des traitements ; `close` libère la connexion."""

    start: StartWorkflow
    resume: ResumeWorkflow
    runs: GetRun
    inspect_runs: Callable[[str, set[str], int, int], list[RunInspection]]
    inspect_run: Callable[[str, str, set[str]], RunInspection | None]
    close: Callable[[], None]
    lock: Callable[[str], AbstractContextManager[None]]
    resume_review: Callable[[str, Mapping[str, Any], str | None], RunState]
    retry: Callable[[str], RunState]

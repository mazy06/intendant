"""Cas d'usage : lancer, reprendre et consulter un traitement ; journaliser ses étapes."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from morphic.socle.orchestration.application.ports import (
    OrchestrationAudit,
    OrchestrationTracer,
    RunIds,
    WorkflowRunner,
)
from morphic.socle.orchestration.domain.run import (
    Decision,
    DecisionRefusedError,
    OrchestrationError,
    RunRequest,
    RunState,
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

    @contextmanager
    def step(
        self, run_id: str, workflow: str, org_unit: str, name: str, outcome: str = "termine"
    ) -> Iterator[None]:
        attributes = {"morphic.workflow": workflow, "morphic.step": name}
        with self.tracer.span(STEP_ACTION, org_unit, attributes=attributes):
            yield
        self.audit.record(STEP_ACTION, org_unit, outcome=outcome, resource=f"{run_id}/{name}")


@dataclass(frozen=True, slots=True)
class StartWorkflow:
    runner: WorkflowRunner
    ids: RunIds
    audit: OrchestrationAudit
    tracer: OrchestrationTracer

    def execute(self, request: RunRequest) -> RunState:
        run_id = self.ids.new(request.workflow)
        with self.tracer.span(
            START_ACTION, request.org_unit, attributes={"morphic.workflow": request.workflow}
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
    close: Callable[[], None]

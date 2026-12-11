"""Cas d'usage de l'orchestration, avec un exécuteur en mémoire."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from intendant.socle.audit.public import AuditRecorder
from intendant.socle.orchestration.application.use_cases import (
    GetRun,
    ResumeWorkflow,
    StartWorkflow,
    StepJournal,
)
from intendant.socle.orchestration.domain.run import (
    Decision,
    DecisionRefusedError,
    InvalidRunRequestError,
    RunRequest,
    RunState,
    RunStatus,
    UnknownRunError,
)
from tests.fakes.audit import InMemoryAuditLog
from tests.fakes.llm import RecordingLlmTracer
from tests.fakes.orchestration import ScriptedRunner, SequentialIds

pytestmark = pytest.mark.unit


class _Clock:
    def now(self) -> datetime:
        return datetime(2026, 12, 10, tzinfo=UTC)


class World:
    def __init__(self, *, pause: bool = True) -> None:
        self.runner = ScriptedRunner(pause=pause)
        self.log = InMemoryAuditLog()
        self.tracer = RecordingLlmTracer()

    def recorder(self, actor: str) -> AuditRecorder:
        return AuditRecorder(self.log, _Clock(), actor, "socle")

    def start(
        self, org_unit: str = "de/equipements", workflow: str = "approbation_depense"
    ) -> RunState:
        use_case = StartWorkflow(
            self.runner, SequentialIds(), self.recorder("local:a"), self.tracer
        )
        return use_case.execute(RunRequest(workflow, org_unit, {}))

    def resume(self, run_id: str, decider: str, decision: Decision = Decision.APPROUVE) -> RunState:
        return ResumeWorkflow(self.runner, self.recorder("local:b"), self.tracer).execute(
            run_id, decider, decision
        )


def test_start_audits_the_outcome_with_the_run_id() -> None:
    world = World()

    state = world.start()

    assert state.status is RunStatus.EN_ATTENTE
    (event,) = world.log.events
    assert (event.action, event.outcome, event.org_unit, event.resource, event.actor) == (
        "workflow.start",
        "en_attente",
        "de/equipements",
        "approbation_depense-1",
        "local:a",
    )
    assert world.tracer.spans[0][:2] == ("workflow.start", "de/equipements")


def test_finished_start_is_audited_as_finished() -> None:
    world = World(pause=False)

    world.start()

    assert world.log.events[0].outcome == "termine"


def test_refused_start_is_audited_then_raised() -> None:
    world = World()

    with pytest.raises(InvalidRunRequestError):
        world.start(workflow="inconnu")

    assert world.log.events[0].outcome == "refuse"


def test_decision_resumes_and_is_audited_with_the_decider() -> None:
    world = World()
    run = world.start()

    state = world.resume(run.run_id, "de", Decision.REJETE)

    assert (state.status, state.outcome) == (RunStatus.TERMINE, "rejete")
    event = world.log.events[-1]
    assert (event.action, event.outcome, event.org_unit, event.actor) == (
        "workflow.resume",
        "rejete",
        "de/equipements",
        "local:b",
    )


def test_decision_from_another_unit_is_refused_audited_and_not_applied() -> None:
    world = World()
    run = world.start()

    with pytest.raises(DecisionRefusedError):
        world.resume(run.run_id, "fr")

    assert world.runner.resumed == []
    event = world.log.events[-1]
    assert (event.outcome, event.org_unit) == ("refuse", "fr")


def test_second_decision_is_refused() -> None:
    world = World()
    run = world.start()
    world.resume(run.run_id, "de/equipements")

    with pytest.raises(DecisionRefusedError):
        world.resume(run.run_id, "de/equipements")

    assert len(world.runner.resumed) == 1


def test_unknown_run_is_reported() -> None:
    world = World()

    with pytest.raises(UnknownRunError):
        world.resume("absent", "de")
    with pytest.raises(UnknownRunError):
        GetRun(world.runner).execute("absent")


def test_step_is_traced_then_audited_with_its_outcome() -> None:
    world = World()
    journal = StepJournal(world.recorder("local:a"), world.tracer)

    with journal.step("r1", "approbation_depense", "de", "validation_humaine", "approuve"):
        assert world.log.events == []

    (event,) = world.log.events
    assert (event.action, event.outcome, event.resource) == (
        "workflow.step",
        "approuve",
        "r1/validation_humaine",
    )
    assert world.tracer.spans == [
        (
            "workflow.step",
            "de",
            None,
            {"intendant.workflow": "approbation_depense", "intendant.step": "validation_humaine"},
        )
    ]


def test_failed_step_is_not_audited_as_finished() -> None:
    world = World()
    journal = StepJournal(world.recorder("local:a"), world.tracer)

    with pytest.raises(RuntimeError), journal.step("r1", "w", "de", "controle"):
        raise RuntimeError("panne")

    assert world.log.events == []

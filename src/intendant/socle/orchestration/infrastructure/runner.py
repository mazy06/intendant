"""Exécuteur LangGraph : un graphe compilé par traitement, un fil persisté par `run_id`."""

from __future__ import annotations

import sqlite3
import uuid
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from itertools import islice
from typing import Any

import psycopg
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver, CheckpointTuple
from langgraph.graph.state import CompiledStateGraph, StateGraph
from langgraph.types import Command, Durability, StateSnapshot

from intendant.socle.orchestration.application.use_cases import StepJournal
from intendant.socle.orchestration.domain.run import (
    Decision,
    DecisionRefusedError,
    InvalidRunRequestError,
    OrchestrationError,
    RunInspection,
    RunRequest,
    RunState,
    RunStatus,
    UnknownRunError,
)

Graph = StateGraph[Any, Any, Any, Any]
# Chaque étape est écrite en base avant la suivante : une panne ne perd aucune étape terminée,
# et l'état relu juste après un appel est toujours le dernier (l'écriture par défaut est
# asynchrone).
_DURABILITY: Durability = "sync"


@dataclass(frozen=True, slots=True)
class WorkflowDefinition:
    """`build` : le graphe, ses nœuds branchés sur le journal des étapes.
    `initial_state` : valide les entrées et rend l'état de départ (lève `InvalidRunRequestError`).
    """

    build: Callable[[StepJournal], Graph]
    initial_state: Callable[[str, RunRequest], dict[str, Any]]
    review_waits: tuple[str, ...] = ()
    retry_waits: tuple[str, ...] = ()
    retry_steps: tuple[str, ...] = ()


class LangGraphRunner:
    def __init__(
        self,
        definitions: Mapping[str, WorkflowDefinition],
        journal: StepJournal,
        checkpointer: BaseCheckpointSaver[str],
    ) -> None:
        self._definitions = definitions
        self._checkpointer = checkpointer
        self._graphs: dict[str, CompiledStateGraph[Any, Any, Any, Any]] = {
            name: definition.build(journal).compile(checkpointer=checkpointer)
            for name, definition in definitions.items()
        }

    def start(self, run_id: str, request: RunRequest) -> RunState:
        try:
            definition = self._definitions[request.workflow]
        except KeyError:
            raise InvalidRunRequestError(f"traitement inconnu : {request.workflow}") from None
        initial = definition.initial_state(run_id, request)
        self._graphs[request.workflow].invoke(initial, _config(run_id), durability=_DURABILITY)
        return self.state(run_id)

    def resume(self, run_id: str, decision: Decision) -> RunState:
        current = self.state(run_id)
        if current.status is not RunStatus.EN_ATTENTE:
            raise DecisionRefusedError(f"traitement {run_id} : pas en attente de décision")
        if current.versioned_review:
            raise DecisionRefusedError("Cette décision requiert la revue versionnée.")
        if current.retryable:
            raise DecisionRefusedError("Ce traitement requiert une reprise technique.")
        self._graphs[current.workflow].invoke(
            Command(resume=decision.value), _config(run_id), durability=_DURABILITY
        )
        return self.state(run_id)

    def retry(self, run_id: str) -> RunState:
        current = self.state(run_id)
        interrupted = current.status is RunStatus.EN_ATTENTE and current.retryable
        failed = (
            current.status is RunStatus.ECHEC
            and current.step in self._definitions[current.workflow].retry_steps
        )
        if not (interrupted or failed):
            raise DecisionRefusedError("Ce traitement n'attend pas de reprise technique.")
        pending: Command[Any] | None = Command(resume="retry") if interrupted else None
        self._graphs[current.workflow].invoke(pending, _config(run_id), durability=_DURABILITY)
        return self.state(run_id)

    def resume_review(self, run_id: str, data: Mapping[str, Any], outcome: str | None) -> RunState:
        current = self.state(run_id)
        if current.status is not RunStatus.EN_ATTENTE or not current.versioned_review:
            raise DecisionRefusedError("Ce traitement n'attend pas de revue versionnée.")
        self._graphs[current.workflow].invoke(
            Command(resume={"data": dict(data), "outcome": outcome}),
            _config(run_id),
            durability=_DURABILITY,
        )
        return self.state(run_id)

    def state(self, run_id: str) -> RunState:
        saved = self._checkpointer.get_tuple(_config(run_id))
        workflow = saved.checkpoint["channel_values"].get("workflow") if saved else None
        if workflow not in self._graphs:
            raise UnknownRunError(f"traitement inconnu : {run_id}")
        snapshot = self._graphs[workflow].get_state(_config(run_id))
        values = snapshot.values
        waiting = any(task.interrupts for task in snapshot.tasks)
        if not snapshot.next:
            status = RunStatus.TERMINE
        else:
            status = RunStatus.EN_ATTENTE if waiting else RunStatus.ECHEC
        step = snapshot.next[0] if snapshot.next else None
        return RunState(
            run_id=run_id,
            workflow=workflow,
            org_unit=values["org_unit"],
            status=status,
            step=step,
            outcome=values.get("decision"),
            versioned_review=step in self._definitions[workflow].review_waits
            and values.get("versioned_review") is True,
            retryable=step in self._definitions[workflow].retry_waits,
        )

    def inspect_runs(
        self, workflow: str, units: set[str], offset: int, limit: int
    ) -> list[RunInspection]:
        """Dernier état par traitement, dans l'ordre des derniers checkpoints enregistrés."""
        graph = self._graphs[workflow]
        try:
            configs = self._recent_runs(workflow, units, offset, limit)
            return [_inspection(graph.get_state(config)) for config in configs]
        except (psycopg.Error, sqlite3.Error):
            raise OrchestrationError("base des traitements indisponible") from None

    def inspect_run(self, workflow: str, run_id: str, units: set[str]) -> RunInspection | None:
        try:
            saved = self._checkpointer.get_tuple(_config(run_id))
            if saved is not None:
                values = saved.checkpoint["channel_values"]
                if values.get("workflow") == workflow and values.get("org_unit") in units:
                    return _inspection(self._graphs[workflow].get_state(saved.config))
        except (psycopg.Error, sqlite3.Error):
            raise OrchestrationError("base des traitements indisponible") from None
        return None

    def _recent_runs(
        self, workflow: str, units: set[str], offset: int, limit: int
    ) -> list[RunnableConfig]:
        latest = self._latest_checkpoints(workflow, units)
        return [saved.config for saved in islice(latest, offset, offset + limit)]

    def _latest_checkpoints(self, workflow: str, units: set[str]) -> Iterator[CheckpointTuple]:
        seen: set[str] = set()
        before: RunnableConfig | None = None
        while units:
            # Borne la quantité de checkpoints chargés d'un coup par le checkpointer Postgres.
            batch = list(self._checkpointer.list(None, before=before, limit=128))
            if not batch:
                break
            before = batch[-1].config
            for saved in batch:
                values = saved.checkpoint["channel_values"]
                run_id = values.get("run_id")
                if (
                    values.get("workflow") != workflow
                    or values.get("org_unit") not in units
                    or not isinstance(run_id, str)
                    or run_id in seen
                ):
                    continue
                seen.add(run_id)
                yield saved


class UuidRunIds:
    def new(self, workflow: str) -> str:
        return f"{workflow}-{uuid.uuid4().hex}"


def _inspection(snapshot: StateSnapshot) -> RunInspection:
    values = snapshot.values
    return RunInspection(
        run_id=values["run_id"],
        org_unit=values["org_unit"],
        inputs=values["inputs"],
        data=values.get("data", {}),
        step=snapshot.next[0] if snapshot.next else None,
        waiting=any(task.interrupts for task in snapshot.tasks),
        failed=any(task.error is not None for task in snapshot.tasks),
        outcome=values.get("decision"),
    )


def _config(run_id: str) -> RunnableConfig:
    return {"configurable": {"thread_id": run_id}}

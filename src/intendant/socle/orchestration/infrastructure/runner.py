"""Exécuteur LangGraph : un graphe compilé par traitement, un fil persisté par `run_id`."""

from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph, StateGraph
from langgraph.types import Command, Durability

from intendant.socle.orchestration.application.use_cases import StepJournal
from intendant.socle.orchestration.domain.run import (
    Decision,
    DecisionRefusedError,
    InvalidRunRequestError,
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
        self._graphs[current.workflow].invoke(
            Command(resume=decision.value), _config(run_id), durability=_DURABILITY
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
        return RunState(
            run_id=run_id,
            workflow=workflow,
            org_unit=values["org_unit"],
            status=status,
            step=snapshot.next[0] if snapshot.next else None,
            outcome=values.get("decision"),
        )


class UuidRunIds:
    def new(self, workflow: str) -> str:
        return f"{workflow}-{uuid.uuid4().hex}"


def _config(run_id: str) -> RunnableConfig:
    return {"configurable": {"thread_id": run_id}}

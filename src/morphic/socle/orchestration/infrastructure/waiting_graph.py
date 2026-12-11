"""Graphe générique : enregistrement des entrées, puis pause jusqu'à la suite du traitement.

Sert de point d'entrée à un produit qui branchera ses étapes plus tard (le produit A y
branchera l'extraction des documents). Le socle ne connaît pas le produit : le nom du
traitement, de ses étapes et ses entrées obligatoires sont donnés par la racine de
composition.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from morphic.socle.orchestration.application.use_cases import StepJournal
from morphic.socle.orchestration.domain.run import Decision, InvalidRunRequestError, RunRequest
from morphic.socle.orchestration.infrastructure.runner import Graph, WorkflowDefinition


class WaitingState(TypedDict, total=False):
    run_id: str
    workflow: str
    org_unit: str
    inputs: dict[str, str]
    decision: str


def waiting_definition(
    workflow: str,
    record_step: str,
    wait_step: str,
    required: Sequence[str],
    optional: Sequence[str] = (),
) -> WorkflowDefinition:
    """`required` : entrées obligatoires ; `optional` : gardées si présentes. Les autres
    entrées sont écartées : l'état ne garde que ce que le traitement attend."""

    def build(journal: StepJournal) -> Graph:
        def record(state: WaitingState) -> WaitingState:
            with journal.step(state["run_id"], workflow, state["org_unit"], record_step, "termine"):
                return {}

        def wait(state: WaitingState) -> WaitingState:
            answer = Decision(interrupt({name: state["inputs"][name] for name in required}))
            with journal.step(
                state["run_id"], workflow, state["org_unit"], wait_step, answer.value
            ):
                return {"decision": answer.value}

        graph: Graph = StateGraph(WaitingState)
        graph.add_node(record_step, record)
        graph.add_node(wait_step, wait)
        graph.add_edge(START, record_step)
        graph.add_edge(record_step, wait_step)
        graph.add_edge(wait_step, END)
        return graph

    def initial_state(run_id: str, request: RunRequest) -> dict[str, Any]:
        missing = [name for name in required if not request.inputs.get(name)]
        if missing:
            raise InvalidRunRequestError(f"entrées manquantes : {', '.join(missing)}")
        kept = [*required, *(name for name in optional if request.inputs.get(name))]
        return {
            "run_id": run_id,
            "workflow": workflow,
            "org_unit": request.org_unit,
            "inputs": {name: request.inputs[name] for name in kept},
        }

    return WorkflowDefinition(build, initial_state)

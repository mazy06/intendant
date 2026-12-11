"""Graphe générique : enregistrement des entrées, étape produit facultative, puis pause.

Sert de point d'entrée à un produit qui branche ses étapes au fil des stories (le produit A
y branche la lecture des factures électroniques, puis l'extraction). Le socle ne connaît
pas le produit : le nom du traitement, de ses étapes, ses entrées obligatoires et l'étape
produit sont donnés par la racine de composition.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from intendant.socle.orchestration.application.use_cases import StepJournal
from intendant.socle.orchestration.domain.run import Decision, InvalidRunRequestError, RunRequest
from intendant.socle.orchestration.infrastructure.runner import Graph, WorkflowDefinition


class WaitingState(TypedDict, total=False):
    run_id: str
    workflow: str
    org_unit: str
    inputs: dict[str, str]
    data: dict[str, Any]  # données produites par l'étape produit
    next: str  # attente choisie par l'étape produit, ou `END`
    decision: str


@dataclass(frozen=True, slots=True)
class StepResult:
    """`outcome` : résultat audité de l'étape ; `wait` : attente suivante, `None` pour finir."""

    outcome: str
    wait: str | None
    data: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ProductStep:
    """Étape du produit, appelée avec l'UO et les entrées gardées. `waits` : attentes
    qu'elle peut choisir en plus de l'attente par défaut. Une exception met le traitement
    en échec, son état conservé pour l'analyse."""

    name: str
    run: Callable[[str, Mapping[str, str]], StepResult]
    waits: tuple[str, ...] = ()


def waiting_definition(  # noqa: PLR0913 (identifiants du traitement, donnés par la racine)
    workflow: str,
    record_step: str,
    wait_step: str,
    required: Sequence[str],
    optional: Sequence[str] = (),
    *,
    step: ProductStep | None = None,
) -> WorkflowDefinition:
    """`required` : entrées obligatoires ; `optional` : gardées si présentes. Les autres
    entrées sont écartées : l'état ne garde que ce que le traitement attend."""
    waits = (wait_step, *(step.waits if step else ()))
    if len(set(waits)) != len(waits):
        raise ValueError(f"attentes en double : {', '.join(waits)}")

    def build(journal: StepJournal) -> Graph:
        def record(state: WaitingState) -> WaitingState:
            with journal.step(state["run_id"], workflow, state["org_unit"], record_step, "termine"):
                return {}

        def waiting(name: str) -> Any:  # nœud LangGraph : add_node n'accepte pas un Callable
            def wait(state: WaitingState) -> WaitingState:
                answer = Decision(interrupt({key: state["inputs"][key] for key in required}))
                with journal.step(state["run_id"], workflow, state["org_unit"], name, answer.value):
                    return {"decision": answer.value}

            return wait

        graph: Graph = StateGraph(WaitingState)
        graph.add_node(record_step, record)
        for name in waits:
            graph.add_node(name, waiting(name))
            graph.add_edge(name, END)
        graph.add_edge(START, record_step)
        if step is None:
            graph.add_edge(record_step, wait_step)
        else:
            _add_product_step(graph, journal, workflow, record_step, step, waits)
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


def _add_product_step(  # noqa: PLR0913, PLR0917 (morceau de `build`, mêmes identifiants)
    graph: Graph,
    journal: StepJournal,
    workflow: str,
    after: str,
    step: ProductStep,
    waits: tuple[str, ...],
) -> None:
    def run(state: WaitingState) -> WaitingState:
        result = step.run(state["org_unit"], state["inputs"])
        if result.wait is not None and result.wait not in waits:
            raise ValueError(f"{step.name} : attente non déclarée {result.wait}")
        with journal.step(state["run_id"], workflow, state["org_unit"], step.name, result.outcome):
            return {"data": dict(result.data), "next": result.wait or END}

    graph.add_node(step.name, run)
    graph.add_edge(after, step.name)
    graph.add_conditional_edges(step.name, lambda state: state["next"], [*waits, END])

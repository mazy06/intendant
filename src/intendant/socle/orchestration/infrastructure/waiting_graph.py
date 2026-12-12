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
    versioned_review: bool


@dataclass(frozen=True, slots=True)
class StepResult:
    """Résultat audité et destination suivante. `wait` vaut `None` pour finir."""

    outcome: str
    wait: str | None
    data: Mapping[str, Any] = field(default_factory=dict)
    decision: str | None = None
    versioned_review: bool = False


@dataclass(frozen=True, slots=True)
class ProductStep:
    """Étape du produit, appelée avec l'UO, les entrées et le résultat précédent. `waits` : attentes
    qu'elle peut choisir en plus de l'attente par défaut. Une exception met le traitement
    en échec, son état conservé pour l'analyse."""

    name: str
    run: Callable[[str, Mapping[str, str], Mapping[str, Any]], StepResult]
    waits: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class _WaitRoutes:
    reviews: tuple[str, ...]
    followup: str | None
    retries: Mapping[str, str]


def waiting_definition(  # noqa: PLR0913 (identifiants du traitement, donnés par la racine)
    workflow: str,
    record_step: str,
    wait_step: str,
    required: Sequence[str],
    optional: Sequence[str] = (),
    *,
    step: ProductStep | None = None,
    followup: ProductStep | None = None,
    following: Sequence[ProductStep] = (),
    review_waits: tuple[str, ...] = (),
    review_followup: str | None = None,
    retries: Mapping[str, str] | None = None,
) -> WorkflowDefinition:
    """`required` : entrées obligatoires ; `optional` : gardées si présentes. Les autres
    entrées sont écartées : l'état ne garde que ce que le traitement attend.
    Chaque étape peut choisir une étape ultérieure parmi `followup` et `following`."""
    routes = _product_routes(wait_step, step, followup, following)
    waits = tuple(dict.fromkeys([wait_step, *(name for node, _ in routes for name in node.waits)]))
    retry_routes = dict(retries or {})
    if not set(review_waits).issubset(waits):
        raise ValueError("attente de revue non déclarée")
    steps = {node.name for node, _ in routes}
    if (
        not retry_routes.keys() <= set(waits) - set(review_waits)
        or not (set(retry_routes.values()) | ({review_followup} if review_followup else set()))
        <= steps
    ):
        raise ValueError("étape de reprise non déclarée")
    wait_routes = _WaitRoutes(review_waits, review_followup, retry_routes)

    def build(journal: StepJournal) -> Graph:
        def record(state: WaitingState) -> WaitingState:
            with journal.step(state["run_id"], workflow, state["org_unit"], record_step, "termine"):
                return {}

        graph: Graph = StateGraph(WaitingState)
        graph.add_node(record_step, record)
        for name in waits:
            waiter = _waiting_node(journal, workflow, name, required, wait_routes)
            _add_wait(graph, name, waiter, wait_routes)
        graph.add_edge(START, record_step)
        for node, destinations in routes:
            _add_product_step(graph, journal, workflow, node, destinations)
        graph.add_edge(record_step, step.name if step else wait_step)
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

    return WorkflowDefinition(
        build, initial_state, review_waits, tuple(retry_routes), tuple(retry_routes.values())
    )


def _add_wait(graph: Graph, name: str, waiter: Any, routes: _WaitRoutes) -> None:
    if name in routes.retries:
        graph.add_node(name, _retry_node)
        graph.add_edge(name, routes.retries[name])
    else:
        graph.add_node(name, waiter)
        if name in routes.reviews:
            targets = [name, END, *([routes.followup] if routes.followup else [])]
            graph.add_conditional_edges(name, lambda state: state["next"], targets)
        else:
            graph.add_edge(name, END)


def _waiting_node(
    journal: StepJournal,
    workflow: str,
    name: str,
    required: Sequence[str],
    routes: _WaitRoutes,
) -> Any:
    def wait(state: WaitingState) -> WaitingState:
        resumed = interrupt({key: state["inputs"][key] for key in required})
        if name in routes.reviews and state.get("versioned_review", False):
            return _review_transition(name, resumed, routes.followup)
        answer = Decision(resumed)
        with journal.step(state["run_id"], workflow, state["org_unit"], name, answer.value):
            return {"decision": answer.value, "next": END}

    return wait


def _retry_node(state: WaitingState) -> WaitingState:
    if interrupt({"workflow": state["workflow"]}) != "retry":
        raise ValueError("reprise technique invalide")
    return {}


def _review_transition(name: str, resumed: Any, followup: str | None) -> WaitingState:
    if not isinstance(resumed, dict) or not isinstance(resumed.get("data"), dict):
        raise TypeError("reprise de revue invalide")
    data = resumed["data"]
    outcome = resumed.get("outcome")
    if outcome is None:
        return {"data": data, "next": name}
    decision = Decision(outcome)
    destination = followup if decision is Decision.APPROUVE and followup else END
    return {"data": data, "next": destination, "decision": decision.value}


def _product_routes(
    default_wait: str,
    step: ProductStep | None,
    followup: ProductStep | None,
    following: Sequence[ProductStep],
) -> tuple[tuple[ProductStep, tuple[str, ...]], ...]:
    if step is None:
        if followup is not None or following:
            raise ValueError("étape suivante sans étape initiale")
        return ()
    steps = (step, *([followup] if followup is not None else []), *following)
    return tuple(
        (
            node,
            (*_declared_waits(default_wait, node), *(later.name for later in steps[index + 1 :])),
        )
        for index, node in enumerate(steps)
    )


def _declared_waits(wait_step: str, step: ProductStep | None) -> tuple[str, ...]:
    waits = (wait_step, *(step.waits if step else ()))
    if len(set(waits)) != len(waits):
        raise ValueError(f"attentes en double : {', '.join(waits)}")
    return waits


def _add_product_step(
    graph: Graph,
    journal: StepJournal,
    workflow: str,
    step: ProductStep,
    destinations: tuple[str, ...],
) -> None:
    def run(state: WaitingState) -> WaitingState:
        result = step.run(state["org_unit"], state["inputs"], state.get("data", {}))
        if result.wait is not None and result.wait not in destinations:
            raise ValueError(f"{step.name} : destination non déclarée {result.wait}")
        with journal.step(state["run_id"], workflow, state["org_unit"], step.name, result.outcome):
            update: WaitingState = {
                "data": dict(result.data),
                "next": result.wait or END,
                "versioned_review": result.versioned_review,
            }
            if result.decision is not None:
                update["decision"] = result.decision
            return update

    graph.add_node(step.name, run)
    graph.add_conditional_edges(step.name, lambda state: state["next"], [*destinations, END])

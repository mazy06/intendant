"""Graphe d'exemple : approbation d'une dépense, avec pause humaine au-dessus du plafond.

Les nœuds sont minces : ils appellent la règle du domaine et le journal des étapes ; aucune
règle métier ici. `interrupt()` est la première instruction du nœud humain : à la reprise,
LangGraph rejoue le nœud depuis son début, et rien ne doit précéder la pause.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from intendant.socle.orchestration.application.ports import ApprovalPolicySource
from intendant.socle.orchestration.application.use_cases import StepJournal
from intendant.socle.orchestration.domain.approbation import ExpenseRequest, needs_human_approval
from intendant.socle.orchestration.domain.run import Decision, RunRequest
from intendant.socle.orchestration.infrastructure.runner import Graph, WorkflowDefinition

WORKFLOW = "approbation_depense"
CONTROL, HUMAN, RECORD = "controle_plafond", "validation_humaine", "enregistrement"
AUTO_APPROVED = "approuve_auto"


class ExpenseState(TypedDict, total=False):
    run_id: str
    workflow: str
    org_unit: str
    reference: str
    montant: str
    decision: str


def approbation_definition(policies: ApprovalPolicySource) -> WorkflowDefinition:
    def build(journal: StepJournal) -> Graph:
        def step(state: ExpenseState, name: str, outcome: str = "termine") -> Any:
            return journal.step(state["run_id"], WORKFLOW, state["org_unit"], name, outcome)

        def control(state: ExpenseState) -> ExpenseState:
            with step(state, CONTROL):
                ceiling = policies.ceiling_for(state["org_unit"])
                human = needs_human_approval(Decimal(state["montant"]), ceiling)
            return {} if human else {"decision": AUTO_APPROVED}

        def human(state: ExpenseState) -> ExpenseState:
            answer = interrupt({"reference": state["reference"], "montant": state["montant"]})
            decision = Decision(answer)
            with step(state, HUMAN, decision.value):
                return {"decision": decision.value}

        def record(state: ExpenseState) -> ExpenseState:
            with step(state, RECORD):
                return {}  # le produit Documents y créera le brouillon dans l'ERP

        graph: Graph = StateGraph(ExpenseState)
        graph.add_node(CONTROL, control)
        graph.add_node(HUMAN, human)
        graph.add_node(RECORD, record)
        graph.add_edge(START, CONTROL)
        graph.add_conditional_edges(
            CONTROL, lambda s: RECORD if s.get("decision") == AUTO_APPROVED else HUMAN
        )
        graph.add_conditional_edges(
            HUMAN, lambda s: RECORD if s.get("decision") == Decision.APPROUVE else END
        )
        graph.add_edge(RECORD, END)
        return graph

    def initial_state(run_id: str, request: RunRequest) -> dict[str, Any]:
        expense = ExpenseRequest.parse(request.inputs)
        return {
            "run_id": run_id,
            "workflow": WORKFLOW,
            "org_unit": request.org_unit,
            "reference": expense.reference,
            "montant": str(expense.amount),
        }

    return WorkflowDefinition(build, initial_state)

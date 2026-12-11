"""Étapes des scénarios « Traitement en étapes avec pause pour validation humaine » (S6)."""

from __future__ import annotations

import shutil
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pytest_bdd import given, parsers, scenarios, then, when

from intendant.bootstrap.services import AUDIT_LOG, build_workflow_services
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog
from intendant.socle.audit.public import AuditEvent
from intendant.socle.orchestration.public import (
    Decision,
    DecisionRefusedError,
    RunRequest,
    RunState,
    WorkflowServices,
)

pytestmark = pytest.mark.bdd

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"

scenarios("orchestration.feature")


class Monde:
    def __init__(self) -> None:
        self.pack_dir = Path()
        self.actor = ""
        self.exporter = InMemorySpanExporter()
        self.otel = TracerProvider()
        self.otel.add_span_processor(SimpleSpanProcessor(self.exporter))
        self.run_id = ""
        self.refused: DecisionRefusedError | None = None

    def process(self, actor: str, action: Callable[[WorkflowServices], RunState]) -> RunState:
        """Une commande = un processus : ses propres connexions, ouvertes puis fermées."""
        env = {"INTENDANT_ACTOR": actor}
        services = build_workflow_services(self.pack_dir, env, self.otel)
        try:
            return action(services)
        finally:
            services.close()

    def events(self) -> list[AuditEvent]:
        records = JsonlAuditLog(self.pack_dir / AUDIT_LOG).records()
        return [r for r in records if isinstance(r, AuditEvent)]


@pytest.fixture
def monde() -> Iterator[Monde]:
    world = Monde()
    yield world
    world.otel.shutdown()


@given("le pack du groupe Exemple Industries")
def pack(monde: Monde, tmp_path: Path) -> None:
    monde.pack_dir = tmp_path / "exemple-groupe"
    shutil.copytree(DEMO_PACK, monde.pack_dir, ignore=shutil.ignore_patterns(".intendant"))


@given(parsers.parse('l\'acteur "{actor}"'))
def acteur(monde: Monde, actor: str) -> None:
    monde.actor = actor


@given(
    parsers.parse(
        '"{org_unit}" a lancé l\'approbation de la dépense "{reference}" de {montant:d} €'
    )
)
@when(
    parsers.parse('"{org_unit}" lance l\'approbation de la dépense "{reference}" de {montant:d} €')
)
def lancer(monde: Monde, org_unit: str, reference: str, montant: int) -> None:
    request = RunRequest(
        "approbation_depense", org_unit, {"reference": reference, "montant": str(montant)}
    )
    monde.run_id = monde.process(monde.actor, lambda s: s.start.execute(request)).run_id


@given("le processus redémarre")
def redemarrage(monde: Monde) -> None:
    """Chaque commande ouvre déjà sa propre connexion ; rien ne reste en mémoire."""
    monde.otel.force_flush()


def _decider(monde: Monde, actor: str, org_unit: str, decision: Decision) -> None:
    try:
        monde.process(actor, lambda s: s.resume.execute(monde.run_id, org_unit, decision))
    except DecisionRefusedError as error:
        monde.refused = error


@when(parsers.parse('"{actor}" approuve le traitement pour "{org_unit}"'))
def approuver(monde: Monde, actor: str, org_unit: str) -> None:
    _decider(monde, actor, org_unit, Decision.APPROUVE)


@when(parsers.parse('"{actor}" rejette le traitement pour "{org_unit}"'))
def rejeter(monde: Monde, actor: str, org_unit: str) -> None:
    _decider(monde, actor, org_unit, Decision.REJETE)


def _state(monde: Monde) -> RunState:
    return monde.process(monde.actor, lambda s: s.runs.execute(monde.run_id))


@then(parsers.parse('le traitement est "{status}" avec la décision "{outcome}"'))
def termine(monde: Monde, status: str, outcome: str) -> None:
    state = _state(monde)
    assert (state.status.value, state.outcome) == (status, outcome)


@then(parsers.parse('le traitement est "{status}" à l\'étape "{step}"'))
def en_attente(monde: Monde, status: str, step: str) -> None:
    state = _state(monde)
    assert (state.status.value, state.step) == (status, step)


@then("la décision est refusée")
def refusee(monde: Monde) -> None:
    assert monde.refused is not None


@then(parsers.parse('le journal d\'audit contient, pour "{org_unit}", les étapes "{steps}"'))
def etapes(monde: Monde, org_unit: str, steps: str) -> None:
    audited = [
        e.resource.split("/", 1)[1]
        for e in monde.events()
        if e.action == "workflow.step" and e.org_unit == org_unit
    ]
    assert audited == [s.strip() for s in steps.split(",")]


@then(parsers.parse('le lancement et la reprise y sont attribués à "{starter}" et "{decider}"'))
def attribution(monde: Monde, starter: str, decider: str) -> None:
    actors = {e.action: e.actor for e in monde.events() if e.resource == monde.run_id}
    assert actors == {"workflow.start": starter, "workflow.resume": decider}


@then(parsers.parse('chaque étape a une trace avec "intendant.uo" = "{org_unit}"'))
def traces(monde: Monde, org_unit: str) -> None:
    steps = [s for s in monde.exporter.get_finished_spans() if s.name == "workflow.step"]
    assert len(steps) == 3
    assert all(dict(s.attributes or {})["intendant.uo"] == org_unit for s in steps)

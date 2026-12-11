"""Étapes des scénarios « Passerelle LLM : routage, coût et budget par UO » (S5)."""

from __future__ import annotations

import contextlib
import logging
import shutil
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pytest_bdd import given, parsers, scenarios, then, when

from intendant.bootstrap.services import AUDIT_LOG, COST_LEDGER, build_llm_gateway
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog
from intendant.socle.audit.public import AuditEvent
from intendant.socle.llm.infrastructure.ledger import JsonlCostLedger
from intendant.socle.llm.public import (
    BudgetExceededError,
    Completion,
    CompletionRequest,
    Prompt,
    RoutingRefusedError,
    UnitLlmPolicy,
)
from tests.fakes.llm import ScriptedProvider

pytestmark = pytest.mark.bdd

DEMO_PACK = Path(__file__).resolve().parents[3] / "packs" / "exemple-groupe"
INSTRUCTIONS = "Extrais le montant TTC de la facture du fournisseur Durand."
DATA = "Facture 2026-118 adressée à Alice Martin, IBAN FR76 3000 6000 0112 3456 7890 189"

scenarios("passerelle_llm.feature")


class Monde:
    def __init__(self) -> None:
        self.pack_dir = Path()
        self.env: dict[str, str] = {}
        self.exporter = InMemorySpanExporter()
        self.otel = TracerProvider()
        self.otel.add_span_processor(SimpleSpanProcessor(self.exporter))
        self.provider = ScriptedProvider()
        self.completion: Completion | None = None
        self.refusal: Exception | None = None

    def call(self, org_unit: str, *, sensitive: bool, product: str = "documents") -> None:
        gateway = build_llm_gateway(self.pack_dir, self.env, self.otel, self.provider)
        request = CompletionRequest(
            org_unit, product, "extraction_facture", Prompt(INSTRUCTIONS, DATA), sensitive, 2000
        )
        self.completion, self.refusal = None, None
        try:
            self.completion = gateway.complete(request)
        except (RoutingRefusedError, BudgetExceededError) as error:
            self.refusal = error

    def events(self) -> list[AuditEvent]:
        return [
            r
            for r in JsonlAuditLog(self.pack_dir / AUDIT_LOG).records()
            if isinstance(r, AuditEvent)
        ]


@pytest.fixture
def monde() -> Iterator[Monde]:
    world = Monde()
    yield world
    world.otel.shutdown()


@given("le pack du groupe Exemple Industries")
def pack(monde: Monde, tmp_path: Path) -> None:
    monde.pack_dir = tmp_path / "exemple-groupe"
    shutil.copytree(DEMO_PACK, monde.pack_dir, ignore=shutil.ignore_patterns(".intendant"))


@given(
    parsers.parse(
        "un fournisseur LLM simulé qui répond avec {entree:d} jetons d'entrée"
        " et {sortie:d} jetons de sortie"
    )
)
def fournisseur(monde: Monde, entree: int, sortie: int) -> None:
    monde.provider = ScriptedProvider(entree, sortie)


@given(parsers.parse('l\'acteur "{actor}"'))
def acteur(monde: Monde, actor: str) -> None:
    monde.env["INTENDANT_ACTOR"] = actor


@given(parsers.parse('"{org_unit}" a déjà dépensé {montant} € ce mois-ci'))
def depense(monde: Monde, org_unit: str, montant: str) -> None:
    unlimited = UnitLlmPolicy(org_unit, "m", None, ())
    amount = Decimal(montant.replace(",", "."))
    JsonlCostLedger(monde.pack_dir / COST_LEDGER).reserve(
        unlimited, "documents", "local:historique", amount, datetime.now(UTC)
    )


@when(parsers.parse('"{org_unit}" appelle la passerelle pour le produit "{product}"'))
def appel(monde: Monde, org_unit: str, product: str) -> None:
    monde.call(org_unit, sensitive=False, product=product)


@when(parsers.parse('"{org_unit}" appelle la passerelle pour une tâche sensible'))
def appel_sensible(monde: Monde, org_unit: str) -> None:
    monde.call(org_unit, sensitive=True)


@then(parsers.parse('l\'appel est envoyé au modèle "{model}"'))
def modele(monde: Monde, model: str) -> None:
    assert monde.refusal is None, monde.refusal
    assert monde.completion is not None
    assert monde.completion.model == model
    assert monde.provider.calls[-1][0] == model


@then(parsers.parse('le coût de l\'appel est imputé à "{org_unit}" pour le produit "{product}"'))
def imputation(monde: Monde, org_unit: str, product: str) -> None:
    assert monde.completion is not None
    month = datetime.now(UTC).strftime("%Y-%m")
    spent = JsonlCostLedger(monde.pack_dir / COST_LEDGER).spent(month)
    assert spent == {org_unit: monde.completion.cost_eur}
    assert monde.completion.cost_eur == Decimal("0.006020")  # 1000 x 1,72 + 500 x 8,60 par million
    (event,) = monde.events()
    assert (event.org_unit, event.product) == (org_unit, product)


@then(parsers.parse('l\'appel est refusé pour "{reason}"'))
def refus(monde: Monde, reason: str) -> None:
    expected = {"routage": RoutingRefusedError, "budget": BudgetExceededError}[reason]
    assert isinstance(monde.refusal, expected), monde.refusal


@then("aucun appel n'a été envoyé au fournisseur")
def aucun_envoi(monde: Monde) -> None:
    assert monde.provider.calls == []


@then(
    parsers.parse(
        'le journal d\'audit contient un appel "{first}" et un appel "{second}"'
        ' pour l\'UO "{org_unit}"'
    )
)
def audit(monde: Monde, first: str, second: str, org_unit: str) -> None:
    events = monde.events()
    assert [(e.action, e.outcome, e.org_unit) for e in events] == [
        ("llm.complete", first, org_unit),
        ("llm.complete", second, org_unit),
    ]
    assert events[0].resource == "claude-sonnet-5-5"
    assert all(e.actor == "local:conformite" for e in events)


@then(
    parsers.parse(
        'une trace "{name}" porte "intendant.uo" = "{org_unit}" '
        'et "intendant.product" = "{product}"'
    )
)
def trace(monde: Monde, name: str, org_unit: str, product: str) -> None:
    spans = [s for s in monde.exporter.get_finished_spans() if s.name == name]
    assert spans
    attributes = dict(spans[0].attributes or {})
    assert attributes["intendant.uo"] == org_unit
    assert attributes["intendant.product"] == product


@then(
    "ni les instructions ni les données de l'appel n'apparaissent"
    " dans le journal, les traces et les logs"
)
def sans_contenu(monde: Monde, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG), contextlib.suppress(RoutingRefusedError):
        monde.call("exemple-france/bu-services", sensitive=False)
    texts = [
        (monde.pack_dir / AUDIT_LOG).read_text(encoding="utf-8"),
        *(
            path.read_text(encoding="utf-8")
            for path in (monde.pack_dir / COST_LEDGER).glob("couts-*")
        ),
        *(str(span.to_json()) for span in monde.exporter.get_finished_spans()),
        *(r.getMessage() for r in caplog.records if not r.name.startswith("pytest_bdd")),
    ]
    for fragment in ("Durand", "Alice", "FR76", "montant TTC"):
        assert not any(fragment in text for text in texts), fragment

"""Cas d'usage de la passerelle LLM avec faux adaptateurs : aucun appel réel."""

from __future__ import annotations

import dataclasses
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import Mock

import pytest

from intendant.socle.audit.public import AuditRecorder
from intendant.socle.llm.application.errors import PolicyUnavailableError, ProviderError
from intendant.socle.llm.application.gateway import CompletionRequest, LlmGateway
from intendant.socle.llm.domain.gateway import (
    BudgetExceededError,
    ModelSpec,
    RoutingRefusedError,
    UnitLlmPolicy,
)
from intendant.socle.llm.domain.prompt import Prompt, ProviderAnswer
from tests.fakes.audit import InMemoryAuditLog
from tests.fakes.llm import (
    FixedCatalog,
    FixedPolicySource,
    InMemoryCostLedger,
    RecordingLlmTracer,
    ScriptedProvider,
)

pytestmark = pytest.mark.unit

NOW = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
SONNET = ModelSpec(
    "claude-sonnet-5-5", "anthropic", "claude-sonnet-5-5", "anthropic", Decimal(2), Decimal(10)
)
OPUS = ModelSpec(
    "claude-opus-5-5", "anthropic", "claude-opus-5-5", "anthropic", Decimal(4), Decimal(20)
)
LOCAL = ModelSpec("local/de", "openai_compatible", "llama", "local", Decimal(0), Decimal(0))
LINEAGE = (("", Decimal(1000)), ("fr", Decimal(400)), ("fr/services", Decimal(200)))
POLICIES = {
    "fr/services": UnitLlmPolicy("fr/services", "claude-sonnet-5-5", None, LINEAGE),
    "de": UnitLlmPolicy(
        "de", "claude-sonnet-5-5", "local/de", (("", Decimal(1000)), ("de", Decimal(400)))
    ),
}
SECRET_TEXT = "IBAN FR76 3000 6000 0112 3456 7890 189 de Alice Martin"  # noqa: S105 (donnée fictive)


class _Clock:
    def now(self) -> datetime:
        return NOW


class World:
    def __init__(self, provider: ScriptedProvider | None = None) -> None:
        self.provider = provider or ScriptedProvider()
        self.ledger = InMemoryCostLedger()
        self.log = InMemoryAuditLog()
        self.tracer = RecordingLlmTracer()
        self.gateway = LlmGateway(
            policies=FixedPolicySource(POLICIES),
            catalog=FixedCatalog(SONNET, OPUS, LOCAL),
            provider=self.provider,
            ledger=self.ledger,
            audit=AuditRecorder(self.log, _Clock(), "local:conformite", "socle"),
            tracer=self.tracer,
            clock=_Clock(),
            actor="local:conformite",
        )


def _request(org_unit: str = "fr/services", *, sensitive: bool = False) -> CompletionRequest:
    return CompletionRequest(
        org_unit=org_unit,
        product="documents",
        task="extraction_facture",
        prompt=Prompt(instructions="Extrais le montant.", data=SECRET_TEXT),
        sensitive=sensitive,
        max_output_tokens=1000,
    )


def test_call_routes_to_the_unit_model_and_charges_the_real_cost() -> None:
    world = World()

    completion = world.gateway.complete(_request())

    assert completion.model == "claude-sonnet-5-5"
    assert completion.cost_eur == Decimal("0.007000")
    assert world.ledger.spent("2026-12") == {"fr/services": Decimal("0.007000")}
    (line,) = world.ledger.lines.values()
    assert (line.product, line.actor, line.settled) == ("documents", "local:conformite", True)


def test_instructions_and_data_reach_the_provider_separately() -> None:
    world = World()

    world.gateway.complete(_request())

    ((_, prompt, max_tokens),) = world.provider.calls
    assert prompt == Prompt("Extrais le montant.", SECRET_TEXT)
    assert max_tokens == 1000


def test_sensitive_task_goes_to_the_imposed_model() -> None:
    world = World()

    assert world.gateway.complete(_request("de", sensitive=True)).model == "local/de"


def test_sensitive_task_without_imposed_model_is_refused_before_sending() -> None:
    world = World()

    with pytest.raises(RoutingRefusedError):
        world.gateway.complete(_request(sensitive=True))

    assert world.provider.calls == []
    assert [e.outcome for e in world.log.events] == ["refuse_routage"]


def test_call_over_budget_is_refused_before_sending() -> None:
    world = World()
    world.ledger.reserve(POLICIES["fr/services"], "documents", "local:x", Decimal("199.995"), NOW)

    with pytest.raises(BudgetExceededError, match="fr/services"):
        world.gateway.complete(_request())

    assert world.provider.calls == []
    assert world.log.events[-1].outcome == "refuse_budget"
    assert world.log.events[-1].resource == "claude-sonnet-5-5"


def test_failed_call_releases_its_reservation() -> None:
    world = World(ScriptedProvider(failing=True))

    with pytest.raises(ProviderError):
        world.gateway.complete(_request())

    assert world.ledger.spent("2026-12") == {"fr/services": Decimal(0)}
    assert world.log.events[-1].outcome == "echec_fournisseur"


def test_unknown_unit_is_reported_without_any_call() -> None:
    world = World()

    with pytest.raises(PolicyUnavailableError):
        world.gateway.complete(_request("it"))

    assert world.provider.calls == []


def test_accepted_call_is_audited_with_counts_model_and_product_only() -> None:
    world = World()

    world.gateway.complete(_request())

    (event,) = world.log.events
    assert (event.action, event.org_unit, event.product, event.resource, event.outcome) == (
        "llm.complete",
        "fr/services",
        "documents",
        "claude-sonnet-5-5",
        "accepte",
    )
    assert dict(event.details) == {
        "jetons_entree": 1000,
        "jetons_sortie": 500,
        "cout_micro_eur": 7000,
    }
    assert "Alice" not in str(event.canonical())
    assert "montant" not in str(event.canonical())


def test_call_is_traced_with_unit_product_and_task() -> None:
    world = World()

    world.gateway.complete(_request())

    assert world.tracer.spans == [
        ("llm.complete", "fr/services", "documents", {"intendant.task": "extraction_facture"})
    ]


def test_request_identifiers_must_be_technical() -> None:
    """Produit et tâche finissent dans l'audit et les traces : pas de texte libre."""
    with pytest.raises(ValueError, match="product"):
        CompletionRequest("fr", "Documents", "t", Prompt("i", "d"))
    with pytest.raises(ValueError, match="task"):
        CompletionRequest("fr", "documents", "extraire la facture d'Alice", Prompt("i", "d"))


def test_max_output_tokens_must_be_positive() -> None:
    with pytest.raises(ValueError, match="max_output_tokens"):
        CompletionRequest("fr", "documents", "t", Prompt("i", "d"), max_output_tokens=0)


class _FallbackProvider(ScriptedProvider):
    def __init__(self, served: str) -> None:
        super().__init__()
        self._served = served

    def complete(self, model: ModelSpec, prompt: Prompt, max_output_tokens: int) -> ProviderAnswer:
        answer = super().complete(model, prompt, max_output_tokens)
        return dataclasses.replace(answer, served_model=self._served)


def test_cost_follows_the_model_that_actually_answered() -> None:
    """Repli du fournisseur vers un autre modèle du catalogue : on paie ce modèle-là."""
    world = World(_FallbackProvider("local/de"))

    assert world.gateway.complete(_request()).cost_eur == Decimal(0)


def test_unknown_fallback_model_is_priced_at_the_provider_ceiling() -> None:
    """Un modèle hors catalogue a répondu : on facture au plus cher du fournisseur."""
    world = World(_FallbackProvider("modele-hors-catalogue"))

    assert world.gateway.complete(_request()).cost_eur == Decimal("0.014000")


def test_reservation_covers_the_most_expensive_fallback_of_the_provider() -> None:
    """Sonnet tiendrait dans le reste du budget, mais le repli peut répondre avec Opus."""
    world = World()
    sonnet_worst = SONNET.cost(len(_prompt_bytes()), 1000)
    world.ledger.reserve(
        POLICIES["fr/services"], "documents", "local:x", Decimal(200) - sonnet_worst, NOW
    )

    with pytest.raises(BudgetExceededError):
        world.gateway.complete(_request())

    assert world.provider.calls == []


def test_reservation_bounds_input_tokens_by_the_utf8_size_of_the_prompt() -> None:
    """Un jeton fait au moins un octet : la borne ne dépend pas de la langue du texte."""
    world = World()
    opus_worst = OPUS.cost(len(_prompt_bytes()), 1000)
    world.ledger.reserve(
        POLICIES["fr/services"], "documents", "local:x", Decimal(200) - opus_worst, NOW
    )

    world.gateway.complete(_request())

    assert world.provider.calls != []


def test_cost_above_the_reservation_is_charged_and_audited() -> None:
    """Le fournisseur compte plus de jetons que la borne : coût réel imputé, écart audité."""
    world = World(ScriptedProvider(input_tokens=10_000_000, output_tokens=500))

    completion = world.gateway.complete(_request())

    assert completion.cost_eur == Decimal("20.005000")
    assert world.ledger.spent("2026-12") == {"fr/services": Decimal("20.005000")}
    event = world.log.events[-1]
    assert event.outcome == "accepte_hors_reservation"
    assert dict(event.details)["depassement_micro_eur"] > 0


def test_overspending_blocks_the_next_calls() -> None:
    world = World(ScriptedProvider(input_tokens=100_000_000, output_tokens=0))
    world.gateway.complete(_request())  # 200 € réels pour une réservation de quelques centimes

    with pytest.raises(BudgetExceededError):
        world.gateway.complete(_request())


def _prompt_bytes() -> bytes:
    return ("Extrais le montant." + SECRET_TEXT).encode()


def test_provider_refusal_is_charged_without_delivering_text() -> None:
    world = World()

    provider = Mock(complete=Mock(return_value=ProviderAnswer("", 1000, 500, refused=True)))
    gateway = dataclasses.replace(world.gateway, provider=provider)
    with pytest.raises(ProviderError, match="réponse refusée"):
        gateway.complete(_request())
    assert world.ledger.spent("2026-12") == {"fr/services": Decimal("0.007000")}
    assert next(iter(world.log.records())).outcome == "refuse_fournisseur"

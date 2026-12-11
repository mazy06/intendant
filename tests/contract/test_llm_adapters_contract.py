"""Adaptateurs de la passerelle LLM : catalogue, registre des coûts, fournisseurs.

Les fournisseurs parlent à un serveur HTTP local qui imite les API : aucun appel réel.
"""

from __future__ import annotations

import contextlib
import json
import stat
import threading
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import anthropic
import pytest

from intendant.socle.llm.application.errors import ProviderError
from intendant.socle.llm.application.ports import CostLedger
from intendant.socle.llm.domain.gateway import (
    BudgetExceededError,
    ModelSpec,
    UnitLlmPolicy,
    UnknownModelError,
)
from intendant.socle.llm.domain.prompt import Prompt
from intendant.socle.llm.infrastructure.catalog import Endpoint, YamlModelCatalog
from intendant.socle.llm.infrastructure.ledger import JsonlCostLedger, LedgerError
from intendant.socle.llm.infrastructure.providers import (
    AnthropicProvider,
    OpenAICompatibleProvider,
    ProviderRouter,
    SimulatedProvider,
)
from tests.fakes.llm import InMemoryCostLedger, ScriptedProvider

pytestmark = pytest.mark.contract

PRODUCT_CATALOG = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "intendant"
    / "socle"
    / "llm"
    / "infrastructure"
    / "data"
    / "models.yaml"
)
DEC = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
JAN = datetime(2027, 1, 2, 9, 0, tzinfo=UTC)
POLICY = UnitLlmPolicy(
    "fr/services",
    "m",
    None,
    (("", Decimal(1000)), ("fr", Decimal(400)), ("fr/services", Decimal(10))),
)
SIBLING = UnitLlmPolicy(
    "fr/equipements",
    "m",
    None,
    (("", Decimal(1000)), ("fr", Decimal(400)), ("fr/equipements", Decimal(10))),
)
PROMPT = Prompt("Résume.", "Données du client")


# Catalogue


def test_product_catalog_converts_public_prices_to_euros() -> None:
    catalog = YamlModelCatalog(PRODUCT_CATALOG)

    sonnet = catalog.get("claude-sonnet-5-5")
    assert (sonnet.provider, sonnet.provider_model) == ("anthropic", "claude-sonnet-5-5")
    assert sonnet.input_eur_per_mtok == Decimal("1.72")
    assert sonnet.output_eur_per_mtok == Decimal("8.60")
    local = catalog.get("local/modele-heberge-en-allemagne")
    assert local.provider == "openai_compatible"
    assert local.cost(10_000, 10_000) == Decimal(0)
    assert catalog.endpoints[local.id] == Endpoint(
        "INTENDANT_LLM_LOCAL_DE_URL", "INTENDANT_LLM_LOCAL_DE_KEY"
    )


def test_ceiling_covers_every_model_the_provider_can_fall_back_to() -> None:
    catalog = YamlModelCatalog(PRODUCT_CATALOG)

    ceiling = catalog.ceiling_for(catalog.get("claude-sonnet-5-5"))
    assert ceiling.input_eur_per_mtok == catalog.get("claude-opus-5-5").input_eur_per_mtok
    assert ceiling.output_eur_per_mtok == catalog.get("claude-opus-5-5").output_eur_per_mtok
    local = catalog.get("local/modele-heberge-en-allemagne")
    assert catalog.ceiling_for(local) == local


def test_unknown_model_is_reported() -> None:
    with pytest.raises(UnknownModelError, match="gpt-x"):
        YamlModelCatalog(PRODUCT_CATALOG).get("gpt-x")


def test_unknown_provider_is_rejected(tmp_path: Path) -> None:
    file = tmp_path / "models.yaml"
    file.write_text(
        "usd_to_eur: 1\nmodels:\n  m: {provider: magie, provider_model: m, hosting: x,"
        " usd_per_mtok: {input: 1, output: 1}}\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="magie"):
        YamlModelCatalog(file)


# Registre des coûts : contrat commun


@pytest.fixture(params=["memoire", "jsonl"])
def ledger(request: pytest.FixtureRequest, tmp_path: Path) -> CostLedger:
    if request.param == "memoire":
        return InMemoryCostLedger()
    return JsonlCostLedger(tmp_path / ".intendant")


def test_reservation_counts_until_settled_with_the_real_cost(ledger: CostLedger) -> None:
    reservation = ledger.reserve(POLICY, "documents", "local:x", Decimal("2.5"), DEC)
    assert ledger.spent("2026-12") == {"fr/services": Decimal("2.5")}

    ledger.settle(reservation, Decimal("0.75"))

    assert ledger.spent("2026-12") == {"fr/services": Decimal("0.75")}


def test_refused_reservation_writes_nothing(ledger: CostLedger) -> None:
    ledger.reserve(POLICY, "documents", "local:x", Decimal(9), DEC)

    with pytest.raises(BudgetExceededError):
        ledger.reserve(POLICY, "documents", "local:x", Decimal(2), DEC)

    assert ledger.spent("2026-12") == {"fr/services": Decimal(9)}


def test_months_are_counted_separately(ledger: CostLedger) -> None:
    ledger.reserve(POLICY, "documents", "local:x", Decimal(9), DEC)

    ledger.reserve(POLICY, "documents", "local:x", Decimal(9), JAN)

    assert ledger.spent("2027-01") == {"fr/services": Decimal(9)}
    assert ledger.spent("2026-11") == {}


def test_sibling_spending_counts_against_the_shared_parent(ledger: CostLedger) -> None:
    parent = UnitLlmPolicy("fr", "m", None, (("", Decimal(1000)), ("fr", Decimal(10))))
    ledger.reserve(SIBLING, "documents", "local:x", Decimal(8), DEC)

    with pytest.raises(BudgetExceededError, match="fr"):
        ledger.reserve(parent, "documents", "local:x", Decimal(3), DEC)


# Registre JSON Lines


def test_concurrent_reservations_never_exceed_the_budget(tmp_path: Path) -> None:
    """Huit appels simultanés de 2 € sur un budget de 10 € : cinq passent, jamais six."""
    ledger = JsonlCostLedger(tmp_path / ".intendant")
    accepted: list[str] = []

    def call() -> None:
        with contextlib.suppress(BudgetExceededError):
            accepted.append(ledger.reserve(POLICY, "documents", "local:x", Decimal(2), DEC))

    threads = [threading.Thread(target=call) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(accepted) == 5
    assert ledger.spent("2026-12") == {"fr/services": Decimal(10)}


def test_ledger_file_is_private_and_excluded_from_git(tmp_path: Path) -> None:
    folder = tmp_path / ".intendant"
    JsonlCostLedger(folder).reserve(POLICY, "documents", "local:x", Decimal(1), DEC)

    file = folder / "couts-2026-12.jsonl"
    assert stat.S_IMODE(file.stat().st_mode) == 0o600
    assert (folder / ".gitignore").read_text(encoding="utf-8") == "*\n"
    assert "Données" not in file.read_text(encoding="utf-8")


def test_unreadable_ledger_blocks_any_reservation(tmp_path: Path) -> None:
    folder = tmp_path / ".intendant"
    ledger = JsonlCostLedger(folder)
    ledger.reserve(POLICY, "documents", "local:x", Decimal(1), DEC)
    with (folder / "couts-2026-12.jsonl").open("a", encoding="utf-8") as stream:
        stream.write("{abîmé\n")

    with pytest.raises(LedgerError, match="ligne 2"):
        ledger.reserve(POLICY, "documents", "local:x", Decimal(1), DEC)


def test_symlinked_ledger_is_refused(tmp_path: Path) -> None:
    folder = tmp_path / ".intendant"
    folder.mkdir()
    target = tmp_path / "ailleurs.txt"
    target.write_text("", encoding="utf-8")
    (folder / "couts-2026-12.jsonl").symlink_to(target)

    with pytest.raises(LedgerError, match="non inscriptible"):
        JsonlCostLedger(folder).reserve(POLICY, "documents", "local:x", Decimal(1), DEC)
    assert target.read_text(encoding="utf-8") == ""


def test_invalid_month_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(LedgerError, match="mois"):
        JsonlCostLedger(tmp_path).spent("../../etc")


# Fournisseurs HTTP simulés


class _Stub:
    def __init__(self) -> None:
        self.status = 200
        self.response: dict[str, object] = {}
        self.requests: list[tuple[str, dict[str, str], dict[str, object]]] = []


@pytest.fixture
def stub() -> Iterator[tuple[_Stub, str]]:
    state = _Stub()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state.requests.append((self.path, dict(self.headers), body))
            payload = json.dumps(state.response).encode()
            self.send_response(state.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_: object) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield state, f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


SONNET = ModelSpec(
    "claude-sonnet-5-5", "anthropic", "claude-sonnet-5-5", "anthropic", Decimal(2), Decimal(10)
)
LOCAL = ModelSpec(
    "local/de", "openai_compatible", "llama-local", "client-de", Decimal(0), Decimal(0)
)


def _message(model: str = "claude-sonnet-5-5", stop: str = "end_turn") -> dict[str, object]:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [{"type": "text", "text": "Montant : 120 €"}],
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": {"input_tokens": 42, "output_tokens": 7},
    }


def _anthropic(url: str) -> AnthropicProvider:
    return AnthropicProvider(
        anthropic.Anthropic(api_key="cle-de-test", base_url=url, max_retries=0)
    )


def test_anthropic_sends_instructions_as_system_and_data_as_user(stub: tuple[_Stub, str]) -> None:
    state, url = stub
    state.response = _message()

    answer = _anthropic(url).complete(SONNET, PROMPT, 2000)

    assert (answer.text, answer.input_tokens, answer.output_tokens, answer.served_model) == (
        "Montant : 120 €",
        42,
        7,
        None,
    )
    path, headers, body = state.requests[0]
    assert path.startswith("/v1/messages")
    assert body["system"] == "Résume."
    assert body["messages"] == [{"role": "user", "content": "Données du client"}]
    assert (body["model"], body["max_tokens"], body["fallbacks"]) == (
        "claude-sonnet-5-5",
        2000,
        "default",
    )
    assert "server-side-fallback-2026-07-01" in headers.get("anthropic-beta", "")


def test_anthropic_reports_the_model_that_actually_answered(stub: tuple[_Stub, str]) -> None:
    state, url = stub
    state.response = _message(model="claude-opus-5-5")

    assert _anthropic(url).complete(SONNET, PROMPT, 100).served_model == "claude-opus-5-5"


def test_anthropic_refusal_is_a_provider_error(stub: tuple[_Stub, str]) -> None:
    state, url = stub
    state.response = _message(stop="refusal")

    with pytest.raises(ProviderError, match="refusé"):
        _anthropic(url).complete(SONNET, PROMPT, 100)


def test_anthropic_http_error_does_not_leak_the_prompt(stub: tuple[_Stub, str]) -> None:
    state, url = stub
    state.status = 500
    state.response = {
        "type": "error",
        "error": {"type": "api_error", "message": "Données du client"},
    }

    with pytest.raises(ProviderError) as error:
        _anthropic(url).complete(SONNET, PROMPT, 100)

    assert str(error.value) == "claude-sonnet-5-5 : erreur 500 du fournisseur"


def test_anthropic_unreachable_is_a_provider_error() -> None:
    with pytest.raises(ProviderError, match="injoignable"):
        _anthropic("http://127.0.0.1:9").complete(SONNET, PROMPT, 100)


def _openai(url: str | None, key: str | None = None) -> OpenAICompatibleProvider:
    env = {k: v for k, v in {"LOCAL_URL": url, "LOCAL_KEY": key}.items() if v is not None}
    return OpenAICompatibleProvider(
        {"local/de": Endpoint("LOCAL_URL", "LOCAL_KEY")}, env, timeout=5
    )


def test_openai_compatible_chat_completion(stub: tuple[_Stub, str]) -> None:
    state, url = stub
    state.response = {
        "choices": [{"message": {"role": "assistant", "content": "Bonjour"}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3},
    }

    answer = _openai(url + "/v1/", key="jeton").complete(LOCAL, PROMPT, 500)

    assert (answer.text, answer.input_tokens, answer.output_tokens) == ("Bonjour", 12, 3)
    path, headers, body = state.requests[0]
    assert path == "/v1/chat/completions"
    assert headers["Authorization"] == "Bearer jeton"
    assert body == {
        "model": "llama-local",
        "max_tokens": 500,
        "messages": [
            {"role": "system", "content": "Résume."},
            {"role": "user", "content": "Données du client"},
        ],
    }


def test_openai_compatible_without_address_is_refused() -> None:
    with pytest.raises(ProviderError, match="LOCAL_URL"):
        _openai(None).complete(LOCAL, PROMPT, 10)


@pytest.mark.parametrize(("status", "response"), [(503, {}), (200, {"choices": []})])
def test_openai_compatible_errors_are_provider_errors(
    stub: tuple[_Stub, str], status: int, response: dict[str, object]
) -> None:
    state, url = stub
    state.status, state.response = status, response

    with pytest.raises(ProviderError):
        _openai(url).complete(LOCAL, PROMPT, 10)


def test_simulated_provider_answers_without_any_model() -> None:
    answer = SimulatedProvider().complete(SONNET, PROMPT, 5)

    assert "simulée" in answer.text
    assert answer.output_tokens == 5
    assert answer.input_tokens == 6


def test_router_dispatches_by_provider_and_rejects_unknown_ones() -> None:
    scripted = ScriptedProvider()
    router = ProviderRouter({"anthropic": scripted})

    router.complete(SONNET, PROMPT, 10)
    assert scripted.calls[0][0] == "claude-sonnet-5-5"
    with pytest.raises(ProviderError, match="non configuré"):
        router.complete(LOCAL, PROMPT, 10)

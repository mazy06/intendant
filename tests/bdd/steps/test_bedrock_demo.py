import shutil
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest
from pytest_bdd import given, scenarios, then, when

from intendant.bootstrap.prepare_bedrock_pack import prepare_pack
from intendant.bootstrap.services import build_llm_gateway, build_llm_spending
from intendant.socle.llm.domain.gateway import BudgetExceededError
from intendant.socle.llm.public import CompletionRequest, Prompt

pytestmark = pytest.mark.bdd
scenarios("bedrock_demo.feature")

FR = "exemple-france/bu-services"
DE = "exemple-deutschland/bu-equipements"
DEMO = Path(__file__).resolve().parents[3] / "packs/exemple-groupe"
ENV = {"OTEL_SDK_DISABLED": "true", "INTENDANT_LLM_PROFILE": "bedrock-demo"}


@given("le pack de démonstration Bedrock préparé", target_fixture="pack")
def cloud_pack(tmp_path: Path) -> Path:
    return prepare_pack(DEMO, tmp_path / "cloud")


def request(unit: str) -> CompletionRequest:
    return CompletionRequest(
        unit,
        "documents",
        "extraction",
        Prompt("Lire.", "Facture fictive."),
        sensitive=True,
        max_output_tokens=10,
    )


@when("les unités française et allemande appellent la passerelle", target_fixture="profiles")
def calls(pack: Path) -> list[str]:
    with patch("intendant.socle.llm.infrastructure.bedrock._runtime") as factory:
        runtime = factory.return_value
        runtime.converse.return_value = {
            "output": {"message": {"content": [{"text": "OK"}]}},
            "usage": {"inputTokens": 100, "outputTokens": 10},
            "stopReason": "end_turn",
        }
        gateway = build_llm_gateway(pack, ENV)
        assert gateway.complete(request(FR)).text == "OK"
        assert gateway.complete(request(DE)).text == "OK"
        return [call.kwargs["modelId"] for call in runtime.converse.call_args_list]


@then("les appels utilisent les profils Nova UE déclarés et les coûts sont imputés aux unités")
def assert_models(pack: Path, profiles: list[str]) -> None:
    assert profiles == ["eu.amazon.nova-lite-v1:0", "eu.amazon.nova-micro-v1:0"]
    month = build_llm_gateway(pack, ENV).clock.now().strftime("%Y-%m")
    spending = build_llm_spending(pack).execute(month)
    assert spending[FR] > Decimal(0)
    assert spending[DE] > Decimal(0)


@then("un budget épuisé bloque l'appel avant Bedrock")
def assert_limit(pack: Path, tmp_path: Path) -> None:
    copy = tmp_path / "precaution"
    shutil.copytree(pack, copy)
    gateway = build_llm_gateway(copy, ENV)
    policy = gateway.policies.policy_for(FR)
    budget = dict(policy.budgets)[FR]
    now = gateway.clock.now()
    spent = gateway.ledger.spent(now.strftime("%Y-%m"))[FR]
    gateway.ledger.reserve(
        policy,
        "documents",
        gateway.actor,
        budget - spent - Decimal("0.000001"),
        now,
    )
    with patch("intendant.socle.llm.infrastructure.bedrock._runtime") as runtime:
        with pytest.raises(BudgetExceededError):
            gateway.complete(request(FR))
        runtime.assert_not_called()

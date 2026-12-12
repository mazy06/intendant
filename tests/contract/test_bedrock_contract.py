from dataclasses import replace
from decimal import Decimal
from secrets import token_hex
from unittest.mock import patch

import pytest

from intendant.socle.llm.application.errors import ProviderError
from intendant.socle.llm.domain.gateway import ModelSpec
from intendant.socle.llm.domain.prompt import Prompt
from intendant.socle.llm.infrastructure.bedrock import BedrockProvider

pytestmark = pytest.mark.contract
MODEL = ModelSpec(
    "nova-lite", "bedrock", "eu.amazon.nova-lite-v1:0", "aws-eu", Decimal("0.06"), Decimal("0.24")
)


def test_converse_keeps_data_out_of_system_and_returns_measured_usage() -> None:
    with patch("intendant.socle.llm.infrastructure.bedrock._runtime") as factory:
        api = factory.return_value
        api.converse.return_value = {
            "output": {"message": {"content": [{"text": "A"}, {"text": "B"}]}},
            "usage": {"inputTokens": 25, "outputTokens": 12},
            "stopReason": "end_turn",
        }
        result = BedrockProvider().complete(MODEL, Prompt("Consigne.", "Facture."), 50)
        api.converse.assert_called_once_with(
            modelId=MODEL.provider_model,
            system=[{"text": "Consigne."}],
            messages=[{"role": "user", "content": [{"text": "Facture."}]}],
            inferenceConfig={"maxTokens": 50},
        )
        assert (result.text, result.input_tokens, result.output_tokens) == ("AB", 25, 12)


@pytest.mark.parametrize(
    "provider_model", ["global.amazon.nova-lite-v1:0", "eu.other", "amazon.nova-lite-v1:0"]
)
def test_profile_outside_allowlist_does_not_open_a_client(provider_model: str) -> None:
    with patch("intendant.socle.llm.infrastructure.bedrock._runtime") as factory:
        with pytest.raises(ProviderError, match="profil"):
            BedrockProvider().complete(
                replace(MODEL, provider_model=provider_model), Prompt("Consigne.", "Facture."), 20
            )
        factory.assert_not_called()


def test_refusal_exposes_usage_to_gateway_without_exposing_response() -> None:
    with patch("intendant.socle.llm.infrastructure.bedrock._runtime") as factory:
        factory.return_value.converse.return_value = {
            "output": {"message": {"content": [{"text": "une donnée non exposée"}]}},
            "usage": {"inputTokens": 30, "outputTokens": 1},
            "stopReason": "content_filtered",
        }
        result = BedrockProvider().complete(MODEL, Prompt("Consigne.", "Facture."), 30)
        assert result.refused
        assert result.text == ""
        assert result.input_tokens == 30


def test_sdk_contract_for_converse_without_network() -> None:
    from boto3.session import Session  # noqa: PLC0415 (client SDK limité à ce test)
    from botocore.stub import Stubber  # noqa: PLC0415

    client = Session(
        aws_access_key_id="synthetic", aws_secret_access_key=token_hex(16), region_name="eu-west-3"
    ).client("bedrock-runtime")
    with (
        Stubber(client) as sdk,
        patch("intendant.socle.llm.infrastructure.bedrock._runtime", return_value=client),
    ):
        sdk.add_response(
            "converse",
            {
                "output": {"message": {"role": "assistant", "content": [{"text": "OK"}]}},
                "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2},
                "stopReason": "end_turn",
                "metrics": {"latencyMs": 1},
            },
            {
                "modelId": MODEL.provider_model,
                "system": [{"text": "Consigne."}],
                "messages": [{"role": "user", "content": [{"text": "Facture."}]}],
                "inferenceConfig": {"maxTokens": 30},
            },
        )
        assert BedrockProvider().complete(MODEL, Prompt("Consigne.", "Facture."), 30).text == "OK"
        sdk.assert_no_pending_responses()

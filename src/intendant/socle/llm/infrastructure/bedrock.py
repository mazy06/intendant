"""Adaptateur Amazon Bedrock Converse pour la démonstration UE."""

from collections.abc import Mapping
from functools import cache
from typing import Any, Protocol, cast

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError, ConnectionClosedError, ReadTimeoutError

from intendant.socle.llm.application.errors import ProviderError, UnconfirmedProviderUsageError
from intendant.socle.llm.domain.gateway import ModelSpec
from intendant.socle.llm.domain.prompt import Prompt, ProviderAnswer

_PROFILES = frozenset({"eu.amazon.nova-lite-v1:0", "eu.amazon.nova-micro-v1:0"})
_NORMAL_STOPS = frozenset({"end_turn", "max_tokens", "stop_sequence"})
_REGION = "eu-west-3"


class _BedrockRuntime(Protocol):
    def converse(self, **kwargs: Any) -> Mapping[str, Any]: ...


@cache
def _runtime() -> _BedrockRuntime:
    return cast(
        "_BedrockRuntime",
        boto3.client(
            "bedrock-runtime",
            region_name=_REGION,
            endpoint_url=f"https://bedrock-runtime.{_REGION}.amazonaws.com",
            config=Config(
                connect_timeout=5,
                read_timeout=90,
                retries={"total_max_attempts": 1},
            ),
        ),
    )


class BedrockProvider:
    def complete(self, model: ModelSpec, prompt: Prompt, max_output_tokens: int) -> ProviderAnswer:
        if model.provider_model not in _PROFILES:
            raise ProviderError(f"{model.id} : profil Bedrock UE indisponible")
        try:
            result = _runtime().converse(
                modelId=model.provider_model,
                system=[{"text": prompt.instructions}],
                messages=[{"role": "user", "content": [{"text": prompt.data}]}],
                inferenceConfig={"maxTokens": max_output_tokens},
            )
        except (ReadTimeoutError, ConnectionClosedError):
            raise UnconfirmedProviderUsageError(
                f"{model.id} : consommation Bedrock non confirmée"
            ) from None
        except (BotoCoreError, ClientError):
            raise ProviderError(f"{model.id} : appel Bedrock indisponible") from None
        try:
            usage = result["usage"]
            input_tokens = _tokens(usage["inputTokens"])
            output_tokens = _tokens(usage["outputTokens"])
        except (KeyError, TypeError, ValueError):
            raise UnconfirmedProviderUsageError(
                f"{model.id} : consommation Bedrock non vérifiable"
            ) from None
        text = _text(result)
        return ProviderAnswer(text, input_tokens, output_tokens, refused=not text)


def _tokens(value: object) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("Nombre de jetons invalide")
    return value


def _text(result: Mapping[str, Any]) -> str:
    reason = result.get("stopReason")
    if not isinstance(reason, str) or reason not in _NORMAL_STOPS:
        return ""
    try:
        blocks = result["output"]["message"]["content"]
        return "".join(block["text"] for block in blocks)
    except (KeyError, TypeError):
        return ""

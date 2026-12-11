"""Fournisseurs de modèles : Anthropic (SDK officiel), compatible OpenAI (Mistral, vLLM,
Ollama, Bedrock via passerelle) et simulé (démonstration sans clé).

Aucun adaptateur ne journalise le prompt ni la réponse ; les erreurs citent le modèle et le
code d'état, jamais le contenu.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import anthropic

from intendant.socle.llm.application.errors import ProviderError
from intendant.socle.llm.application.ports import LlmProvider
from intendant.socle.llm.domain.gateway import ModelSpec, estimate_tokens
from intendant.socle.llm.domain.prompt import Prompt, ProviderAnswer
from intendant.socle.llm.infrastructure.catalog import Endpoint

# Repli côté serveur quand un modèle refuse pour raison de sécurité : l'API choisit le modèle
# de repli selon la catégorie du refus ; le coût suit le modèle qui a réellement répondu.
_FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicProvider:
    """API Messages via le SDK `anthropic`. Identifiants : `ANTHROPIC_API_KEY` ou profil
    `ant auth login`, résolus par le SDK."""

    def __init__(self, client: anthropic.Anthropic | None = None) -> None:
        self._client = client

    def complete(self, model: ModelSpec, prompt: Prompt, max_output_tokens: int) -> ProviderAnswer:
        try:
            response = self._sdk().beta.messages.create(
                model=model.provider_model,
                max_tokens=max_output_tokens,
                system=prompt.instructions,
                messages=[{"role": "user", "content": prompt.data}],
                betas=[_FALLBACK_BETA],
                fallbacks="default",
            )
        except anthropic.APIStatusError as error:
            raise ProviderError(f"{model.id} : erreur {error.status_code} du fournisseur") from None
        except anthropic.APIConnectionError:
            raise ProviderError(f"{model.id} : fournisseur injoignable") from None
        if response.stop_reason == "refusal":
            raise ProviderError(f"{model.id} : le modèle a refusé la demande")
        text = "".join(block.text for block in response.content if block.type == "text")
        served = response.model if response.model != model.provider_model else None
        return ProviderAnswer(
            text, response.usage.input_tokens, response.usage.output_tokens, served
        )

    def _sdk(self) -> anthropic.Anthropic:
        if self._client is None:
            try:
                self._client = anthropic.Anthropic(timeout=120.0, max_retries=2)
            except anthropic.AnthropicError:
                raise ProviderError("Anthropic : aucun identifiant configuré") from None
        return self._client


class OpenAICompatibleProvider:
    """`POST {base_url}/chat/completions`, adresse et clé lues dans l'environnement."""

    def __init__(
        self,
        endpoints: Mapping[str, Endpoint],
        env: Mapping[str, str],
        *,
        timeout: float = 120.0,
    ) -> None:
        self._endpoints = endpoints
        self._env = env
        self._timeout = timeout

    def complete(self, model: ModelSpec, prompt: Prompt, max_output_tokens: int) -> ProviderAnswer:
        endpoint = self._endpoints[model.id]
        base_url = self._env.get(endpoint.base_url_env, "").rstrip("/")
        if urlsplit(base_url).scheme not in {"http", "https"}:
            raise ProviderError(f"{model.id} : adresse absente ({endpoint.base_url_env})")
        headers = {"Content-Type": "application/json"}
        if endpoint.api_key_env and (key := self._env.get(endpoint.api_key_env)):
            headers["Authorization"] = f"Bearer {key}"
        body = {
            "model": model.provider_model,
            "max_tokens": max_output_tokens,
            "messages": [
                {"role": "system", "content": prompt.instructions},
                {"role": "user", "content": prompt.data},
            ],
        }
        request = Request(  # noqa: S310 (schéma http/https vérifié ci-dessus)
            f"{base_url}/chat/completions", json.dumps(body).encode(), headers, method="POST"
        )
        try:
            with urlopen(request, timeout=self._timeout) as response:  # noqa: S310 (idem)
                document = json.loads(response.read())
        except HTTPError as error:
            raise ProviderError(f"{model.id} : erreur {error.code} du fournisseur") from None
        except (URLError, TimeoutError, ValueError):
            raise ProviderError(
                f"{model.id} : fournisseur injoignable ou réponse illisible"
            ) from None
        try:
            text = document["choices"][0]["message"]["content"]
            usage = document["usage"]
            return ProviderAnswer(
                text, int(usage["prompt_tokens"]), int(usage["completion_tokens"])
            )
        except (KeyError, IndexError, TypeError, ValueError):
            raise ProviderError(f"{model.id} : réponse hors format") from None


class SimulatedProvider:
    """Démonstration sans clé ni modèle (`INTENDANT_LLM_SIMULATION=1`) : réponse fixe, jetons
    estimés. Toute la chaîne (routage, budget, coût, audit, traces) s'exécute réellement."""

    TEXT = "Réponse simulée par Intendant : aucun modèle n'a été appelé."

    def complete(self, model: ModelSpec, prompt: Prompt, max_output_tokens: int) -> ProviderAnswer:  # noqa: ARG002 (port)
        output = min(max_output_tokens, estimate_tokens(self.TEXT))
        return ProviderAnswer(self.TEXT, estimate_tokens(prompt.instructions + prompt.data), output)


class ProviderRouter:
    """Aiguille chaque appel vers l'adaptateur du fournisseur du modèle."""

    def __init__(self, providers: Mapping[str, LlmProvider]) -> None:
        self._providers = providers

    def complete(self, model: ModelSpec, prompt: Prompt, max_output_tokens: int) -> ProviderAnswer:
        try:
            provider = self._providers[model.provider]
        except KeyError:
            raise ProviderError(
                f"{model.id} : fournisseur {model.provider} non configuré"
            ) from None
        return provider.complete(model, prompt, max_output_tokens)

"""Catalogue des modèles, lu depuis un fichier YAML versionné avec le produit."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

import yaml

from intendant.socle.llm.domain.gateway import ModelSpec, UnknownModelError, price_ceiling

PROVIDERS = frozenset({"anthropic", "bedrock", "openai_compatible"})
# Fournisseurs dont le serveur peut faire répondre un autre de leurs modèles (repli).
SERVER_FALLBACK = frozenset({"anthropic"})


@dataclass(frozen=True, slots=True)
class Endpoint:
    """Où joindre un modèle compatible OpenAI : noms des variables d'environnement."""

    base_url_env: str
    api_key_env: str | None


class YamlModelCatalog:
    def __init__(self, path: Path) -> None:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        rate = _decimal(document["usd_to_eur"], "usd_to_eur")
        self._models: dict[str, ModelSpec] = {}
        self._endpoints: dict[str, Endpoint] = {}
        for model_id, entry in document["models"].items():
            if entry["provider"] not in PROVIDERS:
                raise ValueError(f"{model_id} : fournisseur inconnu {entry['provider']!r}")
            prices = entry["usd_per_mtok"]
            self._models[model_id] = ModelSpec(
                id=model_id,
                provider=entry["provider"],
                provider_model=entry["provider_model"],
                hosting=entry["hosting"],
                input_eur_per_mtok=_decimal(prices["input"], model_id) * rate,
                output_eur_per_mtok=_decimal(prices["output"], model_id) * rate,
            )
            if entry["provider"] == "openai_compatible":
                self._endpoints[model_id] = Endpoint(
                    entry["base_url_env"], entry.get("api_key_env")
                )

    def get(self, model_id: str) -> ModelSpec:
        try:
            return self._models[model_id]
        except KeyError:
            raise UnknownModelError(f"modèle absent du catalogue : {model_id}") from None

    def ceiling_for(self, model: ModelSpec) -> ModelSpec:
        """Repli côté serveur : tout modèle du même fournisseur au catalogue peut répondre.

        Un modèle hors catalogue qui répondrait est facturé à ce même plafond ; à tenir à jour
        quand le fournisseur publie un modèle plus cher.
        """
        if model.provider not in SERVER_FALLBACK:
            return model
        peers = tuple(m for m in self._models.values() if m.provider == model.provider)
        return price_ceiling(model, peers)

    @property
    def endpoints(self) -> Mapping[str, Endpoint]:
        """Adresses des modèles compatibles OpenAI, par identifiant de modèle."""
        return dict(self._endpoints)


def _decimal(value: object, where: str) -> Decimal:
    try:
        return Decimal(str(value))
    except InvalidOperation:
        raise ValueError(f"{where} : nombre attendu") from None

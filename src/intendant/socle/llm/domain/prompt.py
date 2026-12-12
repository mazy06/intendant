"""Ce qui part vers un modèle et ce qui en revient."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Prompt:
    """Instructions (de confiance, écrites par le produit) séparées des données (non fiables)."""

    instructions: str
    data: str


@dataclass(frozen=True, slots=True)
class ProviderAnswer:
    """`served_model` : modèle qui a réellement répondu, s'il diffère (repli du fournisseur)."""

    text: str
    input_tokens: int
    output_tokens: int
    served_model: str | None = None
    refused: bool = False

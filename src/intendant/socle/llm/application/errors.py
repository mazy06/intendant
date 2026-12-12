"""Erreurs de la couche application de la passerelle LLM."""

from __future__ import annotations

from intendant.socle.llm.domain.gateway import LlmError


class ProviderError(LlmError):
    """Le fournisseur n'a pas rendu de réponse exploitable. Le message ne cite pas le prompt."""


class UnconfirmedProviderUsageError(ProviderError):
    """L'appel a pu être facturé : la réservation reste au registre."""


class PolicyUnavailableError(LlmError):
    """Les règles LLM de l'UO sont introuvables (UO inconnue, pack invalide)."""

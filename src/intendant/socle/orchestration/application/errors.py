"""Erreurs de la couche application de l'orchestration."""

from __future__ import annotations

from intendant.socle.orchestration.domain.run import OrchestrationError


class PolicyUnavailableError(OrchestrationError):
    """Les règles de l'UO sont introuvables (UO inconnue, pack invalide)."""

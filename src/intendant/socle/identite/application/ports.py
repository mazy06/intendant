"""Ports de l'identité."""

from __future__ import annotations

from typing import Protocol

from intendant.socle.identite.domain.identity import Identity


class TokenVerifier(Protocol):
    def verify(self, token: str) -> Identity:
        """Lève `AuthenticationError` (jeton refusé) ou `IdentityProviderUnavailableError`."""
        ...

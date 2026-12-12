"""Borne absolue des accès HTTP à une installation de démonstration."""

from dataclasses import dataclass
from datetime import UTC, datetime

from intendant.socle.identite.application.ports import TokenVerifier
from intendant.socle.identite.domain.identity import AuthenticationError, Identity


@dataclass(frozen=True, slots=True)
class ExpiringDemoVerifier:
    verifier: TokenVerifier
    expires_at: datetime

    def verify(self, token: str) -> Identity:
        if datetime.now(UTC) >= self.expires_at:
            raise AuthenticationError("Accès à la démonstration expiré")
        return self.verifier.verify(token)

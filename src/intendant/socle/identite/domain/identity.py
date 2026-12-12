"""Utilisateur authentifié par le fournisseur d'identité (OIDC)."""

from __future__ import annotations

import re
from dataclasses import dataclass

_SUBJECT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_USER_NAME_MAX = 254


class AuthenticationError(Exception):
    """Jeton absent, invalide, expiré ou émis pour un autre service.

    Le message reste générique : le détail aiderait un attaquant, pas l'utilisateur.
    """


class IdentityProviderUnavailableError(Exception):
    """Les clés du fournisseur d'identité sont injoignables : réessayer plus tard."""


@dataclass(frozen=True, slots=True)
class Identity:
    """`subject` : identifiant stable chez le fournisseur ; `user_name` : identifiant de
    connexion (e-mail), qui relie l'utilisateur à l'annuaire importé."""

    subject: str
    user_name: str
    roles: frozenset[str] = frozenset()
    client_id: str | None = None
    scopes: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if not _SUBJECT.fullmatch(self.subject):
            raise AuthenticationError("jeton invalide")
        if not self.user_name or len(self.user_name) > _USER_NAME_MAX:
            raise AuthenticationError("jeton invalide")

    @property
    def actor(self) -> str:
        """Acteur des événements d'audit, sans donnée personnelle."""
        return f"oidc:{self.subject}"

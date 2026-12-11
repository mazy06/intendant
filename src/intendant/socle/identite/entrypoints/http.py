"""Dépendance FastAPI : l'utilisateur authentifié par le jeton `Authorization: Bearer`."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from intendant.socle.identite.public import (
    AuthenticationError,
    Identity,
    IdentityProviderUnavailableError,
    TokenVerifier,
)

_BEARER = HTTPBearer(auto_error=False, bearerFormat="JWT", description="Jeton d'accès OIDC")
_CHALLENGE = {"WWW-Authenticate": "Bearer"}


def bearer_identity(verifier: TokenVerifier | None) -> Callable[..., Identity]:
    """Sans vérificateur (OIDC non configuré), toute route protégée répond 503 : fermé."""

    def identity(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Security(_BEARER)],
    ) -> Identity:
        if verifier is None:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE, "authentification non configurée"
            )
        if credentials is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "jeton absent", _CHALLENGE)
        try:
            return verifier.verify(credentials.credentials)
        except AuthenticationError:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED, "jeton invalide", _CHALLENGE
            ) from None
        except IdentityProviderUnavailableError:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE, "fournisseur d'identité injoignable"
            ) from None

    return identity

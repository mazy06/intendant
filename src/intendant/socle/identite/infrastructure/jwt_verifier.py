"""Vérification des jetons d'accès OIDC (JWT signés) avec les clés publiques du fournisseur.

Vérifie la signature (RS256 ou ES256, jamais `none` ni HMAC), l'émetteur, l'audience,
l'expiration (30 s de tolérance d'horloge) et la présence du sujet. Les clés (JWKS) sont
mises en cache 5 minutes ; une clé inconnue déclenche un rechargement.

L'utilisateur est identifié par une revendication (par défaut l'e-mail), rapprochée de
l'annuaire. Un e-mail modifiable par son titulaire donnerait le périmètre d'un autre : il
n'est accepté que vérifié par le fournisseur (`email_verified`).
"""

from __future__ import annotations

import jwt
from jwt import PyJWKClient, PyJWKClientConnectionError, PyJWKClientError

from intendant.socle.identite.domain.identity import (
    AuthenticationError,
    Identity,
    IdentityProviderUnavailableError,
)

ALGORITHMS = ("RS256", "ES256")
_LEEWAY_SECONDS = 30
_JWKS_TIMEOUT_SECONDS = 2
_JWKS_CACHE_SECONDS = 300


class JwtTokenVerifier:
    def __init__(
        self, issuer: str, audience: str, jwks_url: str, user_claim: str = "email"
    ) -> None:
        self._issuer = issuer
        self._audience = audience
        self._user_claim = user_claim
        self._keys = PyJWKClient(
            jwks_url, lifespan=_JWKS_CACHE_SECONDS, timeout=_JWKS_TIMEOUT_SECONDS
        )

    def verify(self, token: str) -> Identity:
        try:
            key = self._keys.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                key=key,
                algorithms=list(ALGORITHMS),
                audience=self._audience,
                issuer=self._issuer,
                leeway=_LEEWAY_SECONDS,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
        except PyJWKClientConnectionError:
            raise IdentityProviderUnavailableError("fournisseur d'identité injoignable") from None
        except (jwt.PyJWTError, PyJWKClientError):
            raise AuthenticationError("jeton invalide") from None
        user_name = claims.get(self._user_claim)
        if not isinstance(user_name, str):
            raise AuthenticationError("jeton invalide")
        if self._user_claim == "email" and claims.get("email_verified") is not True:
            raise AuthenticationError("jeton invalide")
        raw_roles = claims.get("intendant_roles")
        roles = (
            frozenset(role for role in raw_roles if isinstance(role, str))
            if isinstance(raw_roles, list)
            else frozenset()
        )
        client = claims.get("azp")
        scope = claims.get("scope")
        return Identity(
            str(claims["sub"]),
            user_name,
            roles,
            client_id=client if isinstance(client, str) else None,
            scopes=frozenset(scope.split()) if isinstance(scope, str) else frozenset(),
        )

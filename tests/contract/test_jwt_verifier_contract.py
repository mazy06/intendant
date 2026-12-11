"""Vérificateur de jetons contre un fournisseur OIDC local : seul un jeton signé par le
fournisseur, pour cette API, non expiré et complet est accepté."""

from __future__ import annotations

import time
from collections.abc import Iterator

import jwt
import pytest

from intendant.socle.identite.infrastructure.jwt_verifier import JwtTokenVerifier
from intendant.socle.identite.public import (
    AuthenticationError,
    Identity,
    IdentityProviderUnavailableError,
)
from tests.fakes.oidc import AUDIENCE, ISSUER, KEY_ID, FakeProvider, fake_provider, private_key

pytestmark = pytest.mark.contract

SUBJECT = "0b6f3c1e-1111-4a8e-9a3e-000000000001"


@pytest.fixture
def provider() -> Iterator[FakeProvider]:
    with fake_provider() as running:
        yield running


def _verifier(provider: FakeProvider) -> JwtTokenVerifier:
    return JwtTokenVerifier(ISSUER, AUDIENCE, provider.jwks_url)


def test_valid_token_gives_the_identity(provider: FakeProvider) -> None:
    identity = _verifier(provider).verify(provider.token("bruno@exemple.test"))

    assert identity == Identity(SUBJECT, "bruno@exemple.test")
    assert identity.actor == f"oidc:{SUBJECT}"


@pytest.mark.parametrize(
    "overrides",
    [
        {"aud": "autre-service"},
        {"iss": "http://pirate.test/realms/intendant"},
        {"exp": int(time.time()) - 120},
        {"exp": None},
        {"sub": None},
        {"email": None},
        {"sub": "../../etc"},
    ],
)
def test_token_for_another_audience_issuer_or_incomplete_is_refused(
    provider: FakeProvider, overrides: dict[str, object]
) -> None:
    with pytest.raises(AuthenticationError, match=r"^jeton invalide$"):
        _verifier(provider).verify(provider.token(**({"email": "bruno@exemple.test"} | overrides)))


@pytest.mark.parametrize("verified", [False, "true", None])
def test_unverified_email_is_refused(provider: FakeProvider, verified: object) -> None:
    # Un e-mail que son titulaire peut changer ne doit pas donner le périmètre d'un autre.
    token = provider.token("bruno@exemple.test", email_verified=verified)

    with pytest.raises(AuthenticationError):
        _verifier(provider).verify(token)


def test_another_user_claim_does_not_need_email_verification(provider: FakeProvider) -> None:
    token = provider.token(None, preferred_username="bruno", email_verified=None)

    identity = JwtTokenVerifier(
        ISSUER, AUDIENCE, provider.jwks_url, user_claim="preferred_username"
    ).verify(token)

    assert identity.user_name == "bruno"


def test_token_signed_by_another_key_is_refused(provider: FakeProvider) -> None:
    forged = provider.token("bruno@exemple.test", signing_key="cle-pirate")

    with pytest.raises(AuthenticationError):
        _verifier(provider).verify(forged)


@pytest.mark.parametrize("algorithm", ["HS256", "none"])
def test_symmetric_or_unsigned_tokens_are_refused(provider: FakeProvider, algorithm: str) -> None:
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": SUBJECT,
        "email": "b@x.test",
        "iat": int(time.time()),
        "exp": int(time.time()) + 300,
    }
    key = "secret-partage-de-test-assez-long-32o" if algorithm == "HS256" else None
    token = jwt.encode(claims, key, algorithm=algorithm, headers={"kid": KEY_ID})

    with pytest.raises(AuthenticationError):
        _verifier(provider).verify(token)


@pytest.mark.parametrize("token", ["", "pas-un-jwt", "a.b.c"])
def test_malformed_token_is_refused(provider: FakeProvider, token: str) -> None:
    with pytest.raises(AuthenticationError):
        _verifier(provider).verify(token)


def test_unreachable_provider_is_reported_as_unavailable() -> None:
    token = jwt.encode({"sub": SUBJECT}, private_key(), algorithm="RS256", headers={"kid": KEY_ID})

    with pytest.raises(IdentityProviderUnavailableError):
        JwtTokenVerifier(ISSUER, AUDIENCE, "http://127.0.0.1:9/certs").verify(token)

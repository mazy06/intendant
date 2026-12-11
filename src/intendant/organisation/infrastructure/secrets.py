"""Adaptateurs `SecretResolver` : variables d'environnement, Vault (KV v2), aiguillage par schéma.

Règle commune : un message d'erreur cite la référence (`vault://secret/x#cle`), jamais une
valeur, un jeton ni le corps d'une réponse du coffre (qui peut contenir des détails internes).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from intendant.organisation.application.errors import SecretNotFoundError
from intendant.organisation.application.ports import SecretResolver
from intendant.organisation.domain.secrets import SecretReference


class EnvSecretResolver:
    """`env://NOM` : variable d'environnement non vide."""

    def __init__(self, environ: Mapping[str, str]) -> None:
        self._environ = environ

    def resolve(self, reference: SecretReference) -> str:
        value = self._environ.get(reference.locator, "")
        if not value:
            raise SecretNotFoundError(f"secret introuvable : {reference}")
        return value


class VaultSecretResolver:
    """`vault://<montage>/<chemin>#<clé>` : lecture KV version 2, jeton dans `X-Vault-Token`."""

    def __init__(self, address: str, token: str, *, timeout: float = 5.0) -> None:
        if urlsplit(address).scheme not in {"http", "https"}:
            raise ValueError("l'adresse de Vault doit commencer par http:// ou https://")
        self._address = address.rstrip("/")
        self._token = token
        self._timeout = timeout

    def resolve(self, reference: SecretReference) -> str:
        mount, path, key = reference.vault_parts()
        url = f"{self._address}/v1/{quote(mount)}/data/{quote(path)}"
        request = Request(url, headers={"X-Vault-Token": self._token})  # noqa: S310 (schéma vérifié)
        try:
            with urlopen(request, timeout=self._timeout) as response:  # noqa: S310 (schéma vérifié)
                body = json.load(response)
        except HTTPError as error:
            if error.code in {403, 404}:
                raise SecretNotFoundError(f"secret introuvable : {reference}") from None
            raise SecretNotFoundError(
                f"coffre Vault en erreur (HTTP {error.code}) pour {reference}"
            ) from None
        except (URLError, TimeoutError, OSError, ValueError):
            raise SecretNotFoundError(f"coffre Vault injoignable pour {reference}") from None
        value = body.get("data", {}).get("data", {}).get(key) if isinstance(body, dict) else None
        if not isinstance(value, str) or not value:
            raise SecretNotFoundError(f"secret introuvable : {reference}")
        return value


class UnconfiguredSecretResolver:
    """Schéma de secret non configuré dans cet environnement : explique ce qui manque."""

    def __init__(self, reason: str) -> None:
        self._reason = reason

    def resolve(self, reference: SecretReference) -> str:
        raise SecretNotFoundError(f"{reference} : {self._reason}")


class SchemeSecretResolver:
    """Aiguille chaque référence vers le coffre de son schéma."""

    def __init__(self, *, env: SecretResolver, vault: SecretResolver) -> None:
        self._resolvers = {"env": env, "vault": vault}

    def resolve(self, reference: SecretReference) -> str:
        return self._resolvers[reference.scheme].resolve(reference)

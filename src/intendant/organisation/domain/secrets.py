"""Références de secrets dans un pack et valeurs de secrets masquées.

Un pack ne contient jamais un secret : il contient une référence (`env://NOM`,
`vault://<montage>/<chemin>#<clé>`) résolue à l'exécution. Une fois résolue, la valeur
est enveloppée dans `SecretValue`, dont toute représentation textuelle est `***`.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

from intendant.organisation.domain.configuration import ConfigValue, EffectiveConfiguration

SecretScheme = Literal["env", "vault"]
MASK = "***"

_ENV_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_VAULT_SEGMENT = r"[A-Za-z0-9_][A-Za-z0-9_.-]*"
_VAULT_LOCATOR = re.compile(rf"(?:{_VAULT_SEGMENT})(?:/{_VAULT_SEGMENT})+#[A-Za-z0-9_.-]+")
_SCHEMES: tuple[SecretScheme, ...] = ("env", "vault")


class InvalidSecretReferenceError(ValueError):
    """Une valeur commence par `env://` ou `vault://` sans respecter le format attendu."""


@dataclass(frozen=True, slots=True)
class SecretReference:
    """Adresse d'un secret : `scheme://locator`."""

    scheme: SecretScheme
    locator: str

    def __str__(self) -> str:
        return f"{self.scheme}://{self.locator}"

    def vault_parts(self) -> tuple[str, str, str]:
        """(montage, chemin, clé) d'une référence Vault : `secret/intendant/fr#url`."""
        if self.scheme != "vault":
            raise ValueError(f"{self} n'est pas une référence vault")
        location, key = self.locator.split("#", 1)
        mount, path = location.split("/", 1)
        return mount, path, key


@dataclass(frozen=True, slots=True)
class SecretValue:
    """Valeur d'un secret résolu : jamais affichée, seulement révélée explicitement."""

    _value: str = field(repr=False)

    def reveal(self) -> str:
        return self._value

    def __str__(self) -> str:
        return MASK

    def __repr__(self) -> str:
        return MASK

    def __format__(self, spec: str) -> str:
        return MASK


def parse_secret_reference(text: str) -> SecretReference | None:
    """La référence portée par `text`, `None` si `text` n'en est pas une.

    Lève `InvalidSecretReferenceError` si `text` a un préfixe de secret mais un format
    invalide : une faute de frappe ne doit jamais devenir une valeur en clair.
    """
    for scheme in _SCHEMES:
        prefix = f"{scheme}://"
        if text.startswith(prefix):
            locator = text.removeprefix(prefix)
            if not _is_valid(scheme, locator):
                raise InvalidSecretReferenceError(_expected_format(scheme))
            return SecretReference(scheme, locator)
    return None


def find_secret_references(values: Mapping[str, ConfigValue]) -> dict[str, SecretReference]:
    """Références portées par les paramètres texte d'une configuration aplatie.

    Lève `InvalidSecretReferenceError` sur la première référence mal formée.
    Complexité : O(n) pour n paramètres.
    """
    found: dict[str, SecretReference] = {}
    for path, value in values.items():
        if isinstance(value, str) and (reference := parse_secret_reference(value)) is not None:
            found[path] = reference
    return found


def _is_valid(scheme: SecretScheme, locator: str) -> bool:
    pattern = _ENV_NAME if scheme == "env" else _VAULT_LOCATOR
    return pattern.fullmatch(locator) is not None and ".." not in locator


def _expected_format(scheme: SecretScheme) -> str:
    if scheme == "env":
        return "référence de secret invalide, format attendu env://NOM_DE_VARIABLE"
    return "référence de secret invalide, format attendu vault://<montage>/<chemin>#<clé>"


@dataclass(frozen=True, slots=True)
class RuntimeConfiguration:
    """Configuration effective d'une UO dont les références de secrets sont résolues."""

    configuration: EffectiveConfiguration
    secrets: Mapping[str, SecretValue]

    def value(self, path: str) -> ConfigValue | SecretValue:
        """Valeur du paramètre ; un secret est rendu masqué (`SecretValue`)."""
        if path in self.secrets:
            return self.secrets[path]
        return self.configuration.value(path)

    def reveal(self, path: str) -> str:
        """Valeur en clair d'un secret, pour le seul connecteur qui en a besoin."""
        if path not in self.secrets:
            raise KeyError(f"{path} n'est pas un secret")
        return self.secrets[path].reveal()

    def origin(self, path: str) -> str:
        return self.configuration.origin(path)

    def secret_paths(self) -> tuple[str, ...]:
        return tuple(sorted(self.secrets))

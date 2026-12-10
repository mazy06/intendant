"""Cas d'usage : configuration effective d'une UO et validation d'un pack."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from morphic.organisation.application.errors import (
    InvalidPackError,
    MissingSecretsError,
    SecretNotFoundError,
)
from morphic.organisation.application.ports import (
    MergePolicyProvider,
    PackSchema,
    PackSource,
    SecretResolver,
)
from morphic.organisation.domain.configuration import (
    ConfigValue,
    ConfigViolation,
    PackFile,
    Resolution,
    resolve_effective_configuration,
)
from morphic.organisation.domain.org_unit import OrgUnitPath
from morphic.organisation.domain.secrets import (
    InvalidSecretReferenceError,
    RuntimeConfiguration,
    SecretValue,
    find_secret_references,
    parse_secret_reference,
)


@dataclass(frozen=True, slots=True)
class ResolveEffectiveConfiguration:
    pack: PackSource
    policies: MergePolicyProvider

    def execute(self, org_unit: OrgUnitPath) -> Resolution:
        return resolve_effective_configuration(
            self.pack.base_layer(), self.pack.layers_for(org_unit), self.policies.load()
        )


@dataclass(frozen=True, slots=True)
class ValidatePack:
    pack: PackSource
    policies: MergePolicyProvider
    schema: PackSchema

    def execute(self) -> tuple[ConfigViolation, ...]:
        """Toutes les erreurs du pack, sans doublon, triées par fichier puis par paramètre.

        1. Schéma et références de secrets, fichier par fichier. S'il y en a, on s'arrête :
           fusionner un pack mal typé produirait des erreurs en double et trompeuses.
        2. Surcharges interdites : chaque UO est résolue, groupe compris ; une violation
           d'une entité apparaît chez tous ses descendants, d'où la déduplication.

        Ne contacte aucun coffre : la CI valide un pack sans en connaître les secrets.
        Complexité : O(F + U x P) pour F paramètres écrits, U UO et P profondeur de l'arbre.
        """
        files = self.pack.files()
        found = set(self.schema.check(files)) | {v for f in files for v in _reference_errors(f)}
        if not found:
            found = self._merge_violations()
        return tuple(sorted(found, key=lambda v: (v.source, v.path)))

    def _merge_violations(self) -> set[ConfigViolation]:
        policy = self.policies.load()
        base = self.pack.base_layer()
        units = [OrgUnitPath(""), *self.pack.org_units()]
        return {
            violation
            for unit in units
            for violation in resolve_effective_configuration(
                base, self.pack.layers_for(unit), policy
            ).violations
        }


@dataclass(frozen=True, slots=True)
class ResolveRuntimeConfiguration:
    """Configuration d'exécution d'une UO : effective, valide, secrets résolus et masqués."""

    resolve: ResolveEffectiveConfiguration
    secrets: SecretResolver

    def execute(self, org_unit: OrgUnitPath) -> RuntimeConfiguration:
        """Lève `InvalidPackError` si le pack est invalide pour cette UO,
        `MissingSecretsError` (toutes les références manquantes) si un secret est introuvable.
        """
        resolution = self.resolve.execute(org_unit)
        if resolution.violations:
            count = len(resolution.violations)
            raise InvalidPackError(f"{count} surcharge(s) interdite(s), voir `pack validate`")
        try:
            references = find_secret_references(resolution.configuration.values)
        except InvalidSecretReferenceError as error:
            bad = _first_invalid_reference(resolution.configuration.values)
            raise InvalidPackError(f"{bad} : {error}") from error
        resolved: dict[str, SecretValue] = {}
        missing: list[str] = []
        for path, reference in references.items():
            try:
                resolved[path] = SecretValue(self.secrets.resolve(reference))
            except SecretNotFoundError:
                missing.append(str(reference))
        if missing:
            raise MissingSecretsError(sorted(missing))
        return RuntimeConfiguration(resolution.configuration, resolved)


@dataclass(frozen=True, slots=True)
class PackServices:
    """Cas d'usage d'un pack, construits par la racine de composition."""

    resolve: ResolveEffectiveConfiguration
    validate: ValidatePack
    runtime: ResolveRuntimeConfiguration


def _reference_errors(file: PackFile) -> Iterator[ConfigViolation]:
    """Références de secrets mal formées d'un fichier, au chemin où le schéma les nomme."""
    for path, value in _leaves(file.content):
        if isinstance(value, str):
            try:
                parse_secret_reference(value)
            except InvalidSecretReferenceError as error:
                yield ConfigViolation(file.source, path, str(error))


def _leaves(node: Mapping[str, ConfigValue], prefix: str = "") -> Iterator[tuple[str, ConfigValue]]:
    for key, value in node.items():
        if isinstance(value, Mapping):
            yield from _leaves(value, f"{prefix}{key}.")
        else:
            yield f"{prefix}{key}", value


def _first_invalid_reference(values: Mapping[str, ConfigValue]) -> str:
    for path, value in sorted(values.items()):
        if isinstance(value, str):
            try:
                parse_secret_reference(value)
            except InvalidSecretReferenceError:
                return path
    return "?"

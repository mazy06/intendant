"""Cas d'usage : configuration effective d'une UO et validation d'un pack."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass

from intendant.organisation.application.directory import DirectoryQueries, ImportDirectory
from intendant.organisation.application.errors import (
    AccessDeniedError,
    InvalidPackError,
    MissingSecretsError,
    OrganisationError,
    SecretNotFoundError,
    UnknownOrgUnitError,
)
from intendant.organisation.application.ports import (
    NO_TRACING,
    AuditTrail,
    DirectoryRepository,
    MergePolicyProvider,
    PackRule,
    PackSchema,
    PackSource,
    SecretResolver,
    Tracer,
)
from intendant.organisation.domain.configuration import (
    ConfigValue,
    ConfigViolation,
    PackFile,
    Resolution,
    resolve_effective_configuration,
)
from intendant.organisation.domain.org_unit import OrgUnitPath
from intendant.organisation.domain.secrets import (
    InvalidSecretReferenceError,
    RuntimeConfiguration,
    SecretValue,
    find_secret_references,
    parse_secret_reference,
)

SECRETS_ACTION = "pack.secrets.resolve"
READ_ACTION = "configuration.read"


@dataclass(frozen=True, slots=True)
class ResolveEffectiveConfiguration:
    """`directory` : l'annuaire importé, s'il y en a un ; ses UO sans fichier héritent."""

    pack: PackSource
    policies: MergePolicyProvider
    directory: DirectoryRepository | None = None
    tracer: Tracer = NO_TRACING

    def execute(self, org_unit: OrgUnitPath) -> Resolution:
        """Lève `UnknownOrgUnitError` si l'UO n'est ni dans le pack ni dans l'annuaire."""
        with self.tracer.span("pack.resolve", org_unit.value):
            if org_unit.value and not self._exists(org_unit):
                raise UnknownOrgUnitError(org_unit.value)
            return resolve_effective_configuration(
                self.pack.base_layer(), self.pack.layers_for(org_unit), self.policies.load()
            )

    def _exists(self, org_unit: OrgUnitPath) -> bool:
        if org_unit in set(self.pack.org_units()):
            return True
        directory = self.directory.load() if self.directory is not None else None
        return directory is not None and directory.contains(org_unit)


@dataclass(frozen=True, slots=True)
class ReadEffectiveConfiguration:
    """Consultation par un membre de l'annuaire : ses UO et leurs descendantes seulement.

    `audit` est attribué à l'utilisateur. Un refus est audité, une lecture ne l'est pas
    (aucun secret n'est révélé). Une UO inconnue est refusée comme une UO interdite :
    la réponse ne dit pas si elle existe.
    """

    resolve: ResolveEffectiveConfiguration
    directory: DirectoryRepository
    audit: AuditTrail

    def readable_units(self, user_name: str) -> tuple[OrgUnitPath, ...]:
        directory = self.directory.load()
        return directory.readable_by(user_name) if directory is not None else ()

    def execute(self, user_name: str, org_unit: OrgUnitPath) -> Resolution:
        """Lève `AccessDeniedError` hors du périmètre de l'utilisateur."""
        if org_unit not in self.readable_units(user_name):
            self.audit.record(READ_ACTION, org_unit.value, outcome="refuse")
            reason = "UO hors de votre périmètre"
            if self.directory.load() is None:
                reason = "annuaire non importé : aucun périmètre connu"
            raise AccessDeniedError(reason)
        return self.resolve.execute(org_unit)


@dataclass(frozen=True, slots=True)
class ValidatePack:
    pack: PackSource
    policies: MergePolicyProvider
    schema: PackSchema
    directory: DirectoryRepository | None = None
    tracer: Tracer = NO_TRACING
    rules: Sequence[PackRule] = ()

    def execute(self) -> tuple[ConfigViolation, ...]:
        """Toutes les erreurs du pack, sans doublon, triées par fichier puis par paramètre.

        1. Schéma, références de secrets et, si un annuaire est importé, surcharges visant
           une UO absente de l'annuaire, fichier par fichier. S'il y en a, on s'arrête :
           fusionner un pack mal typé produirait des erreurs en double et trompeuses.
        2. Surcharges interdites : chaque UO est résolue, groupe compris ; une violation
           d'une entité apparaît chez tous ses descendants, d'où la déduplication.
        3. Règles des produits (`rules`) sur la configuration effective de chaque UO.

        Ne contacte aucun coffre : la CI valide un pack sans en connaître les secrets.
        Complexité : O(F + U x P) pour F paramètres écrits, U UO et P profondeur de l'arbre.
        """
        with self.tracer.span("pack.validate", ""):
            return self._validate()

    def _validate(self) -> tuple[ConfigViolation, ...]:
        files = self.pack.files()
        found = (
            set(self.schema.check(files))
            | {v for f in files for v in _reference_errors(f)}
            | self._directory_violations(files)
        )
        if not found:
            found = self._merge_violations()
        return tuple(sorted(found, key=lambda v: (v.source, v.path)))

    def _directory_violations(self, files: Sequence[PackFile]) -> set[ConfigViolation]:
        directory = self.directory.load() if self.directory is not None else None
        if directory is None:
            return set()
        return {
            ConfigViolation(file.source, "", "UO absente de l'annuaire")
            for file in files
            if file.org_unit is not None and not directory.contains(file.org_unit)
        }

    def _merge_violations(self) -> set[ConfigViolation]:
        policy = self.policies.load()
        base = self.pack.base_layer()
        units = [OrgUnitPath(""), *self.pack.org_units()]
        found: set[ConfigViolation] = set()
        for unit in units:
            resolution = resolve_effective_configuration(base, self.pack.layers_for(unit), policy)
            found.update(resolution.violations)
            for rule in self.rules:
                found.update(rule.check(resolution.configuration))
        return found


@dataclass(frozen=True, slots=True)
class ResolveRuntimeConfiguration:
    """Configuration d'exécution d'une UO : effective, valide, secrets résolus et masqués."""

    resolve: ResolveEffectiveConfiguration
    secrets: SecretResolver
    audit: AuditTrail
    tracer: Tracer = NO_TRACING

    def execute(self, org_unit: OrgUnitPath, scope: str = "") -> RuntimeConfiguration:
        """Lève `InvalidPackError` si le pack est invalide pour cette UO,
        `MissingSecretsError` (toutes les références manquantes) si un secret est introuvable.

        `scope` : section dont les secrets sont résolus (`products.documents.sources`, par
        exemple) ; vide pour toute la configuration. Moindre privilège : un usage ne lit que
        ses secrets, et n'échoue pas faute d'un secret qui ne le concerne pas.

        Résolution des secrets auditée, acceptée ou refusée ; l'événement compte les secrets,
        il ne cite ni référence ni valeur. Sans audit écrit, aucun secret n'est rendu.
        """
        with self.tracer.span(SECRETS_ACTION, org_unit.value):
            try:
                runtime = self._resolve(org_unit, scope)
            except OrganisationError:
                self.audit.record(SECRETS_ACTION, org_unit.value, outcome="refuse")
                raise
            self.audit.record(
                SECRETS_ACTION,
                org_unit.value,
                outcome="accepte",
                details={"secrets": len(runtime.secret_paths())},
            )
            return runtime

    def _resolve(self, org_unit: OrgUnitPath, scope: str) -> RuntimeConfiguration:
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
        in_scope = {
            path: reference
            for path, reference in references.items()
            if not scope or path == scope or path.startswith(f"{scope}.")
        }
        for path, reference in in_scope.items():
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
    import_directory: ImportDirectory
    directory: DirectoryQueries
    read: ReadEffectiveConfiguration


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

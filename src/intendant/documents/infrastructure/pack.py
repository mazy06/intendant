"""Adaptateurs du pack : types effectifs d'une UO (`DocumentTypeSource`) et règle des types
de document pour `intendant pack validate` (port `PackRule` du contexte organisation)."""

from __future__ import annotations

from collections.abc import Mapping

from intendant.documents.application.catalog import DocumentTypeCatalog
from intendant.documents.application.errors import DocumentsError
from intendant.documents.domain.document_type import AutoLimits, DeclaredTypes
from intendant.documents.domain.ingestion import source_problems
from intendant.organisation.public import (
    ConfigViolation,
    EffectiveConfiguration,
    InvalidOrgUnitPathError,
    OrganisationError,
    OrgUnitPath,
    ResolveEffectiveConfiguration,
)

TYPES = "products.documents.types"
SOURCES = "products.documents.sources"
MAX_AUTO_AMOUNT = "products.documents.max_auto_amount"
THRESHOLD = "products.documents.auto_validate_threshold"


def _limits(configuration: EffectiveConfiguration) -> AutoLimits | None:
    """Limites de l'UO ; toujours présentes avec les valeurs par défaut du produit."""
    ceiling = configuration.values.get(MAX_AUTO_AMOUNT)
    threshold = configuration.values.get(THRESHOLD)
    if not isinstance(ceiling, int | float) or not isinstance(threshold, int | float):
        return None
    return AutoLimits(ceiling, threshold)


def _declared(configuration: EffectiveConfiguration) -> DeclaredTypes:
    try:
        types = configuration.value(TYPES)
    except KeyError:
        return DeclaredTypes({})
    prefix = f"{TYPES}."
    origins = {
        path[len(prefix) :]: source
        for path, source in configuration.origins.items()
        if path.startswith(prefix)
    }
    return DeclaredTypes(
        types if isinstance(types, Mapping) else {},
        origins,
        configuration.sources,
        _limits(configuration),
    )


class PackDocumentTypes:
    def __init__(self, resolve: ResolveEffectiveConfiguration) -> None:
        self._resolve = resolve

    def declared(self, org_unit: str) -> DeclaredTypes:
        try:
            resolution = self._resolve.execute(OrgUnitPath(org_unit))
        except (OrganisationError, InvalidOrgUnitPathError) as error:
            raise DocumentsError(str(error)) from error
        if resolution.violations:
            raise DocumentsError("pack invalide, voir `intendant pack validate`")
        return _declared(resolution.configuration)


class DocumentTypesPackRule:
    """Chaque problème est rattaché au fichier qui a fixé la valeur fautive ; pour un
    paramètre manquant, au plus bas fichier qui déclare le type."""

    def __init__(self, catalog: DocumentTypeCatalog) -> None:
        self._catalog = catalog

    def check(self, configuration: EffectiveConfiguration) -> tuple[ConfigViolation, ...]:
        violations = []
        for problem in self._catalog.check(_declared(configuration)):
            type_path = f"{TYPES}.{problem.document_type}"
            path = f"{type_path}.{problem.parameter}"
            try:
                source = configuration.origin(path)
            except KeyError:
                source = configuration.origin(type_path)
            violations.append(ConfigViolation(source, path, problem.reason))
        return tuple(violations)


def sources_of(configuration: EffectiveConfiguration) -> tuple[dict[str, object], dict[str, str]]:
    """Valeurs et origines sous `products.documents.sources`, chemin relatif à la section."""
    prefix = f"{SOURCES}."
    values = {
        path[len(prefix) :]: value
        for path, value in configuration.values.items()
        if path.startswith(prefix)
    }
    origins = {
        path[len(prefix) :]: source
        for path, source in configuration.origins.items()
        if path.startswith(prefix)
    }
    return values, origins


class IngestionSourcesPackRule:
    """Une UO ne déclare qu'un dossier à elle ; une boîte IMAP vient du groupe (ADR-0016)."""

    def check(self, configuration: EffectiveConfiguration) -> tuple[ConfigViolation, ...]:
        return tuple(
            ConfigViolation(problem.file, f"{SOURCES}.{problem.parameter}", problem.reason)
            for problem in source_problems(*sources_of(configuration))
        )

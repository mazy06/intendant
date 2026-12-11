"""Adaptateurs du pack : types effectifs d'une UO (`DocumentTypeSource`) et règle des types
de document pour `morphic pack validate` (port `PackRule` du contexte organisation)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from morphic.documents.application.catalog import DocumentTypeCatalog
from morphic.documents.application.errors import DocumentsError
from morphic.documents.domain.document_type import DeclaredTypes
from morphic.organisation.public import (
    ConfigViolation,
    EffectiveConfiguration,
    InvalidOrgUnitPathError,
    OrganisationError,
    OrgUnitPath,
    ResolveEffectiveConfiguration,
)

TYPES = "products.documents.types"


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
        types if isinstance(types, Mapping) else {}, origins, configuration.sources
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
            raise DocumentsError("pack invalide, voir `morphic pack validate`")
        return _declared(resolution.configuration)


class DocumentTypesPackRule:
    """Chaque problème est rattaché au fichier qui a fixé la valeur fautive ; pour un
    paramètre manquant, au plus bas fichier qui déclare le type."""

    def __init__(self, catalog: DocumentTypeCatalog) -> None:
        self._catalog = catalog

    def check(self, configuration: EffectiveConfiguration) -> tuple[ConfigViolation, ...]:
        declared: Mapping[str, Any] = _declared(configuration).types
        violations = []
        for problem in self._catalog.check(declared):
            type_path = f"{TYPES}.{problem.document_type}"
            path = f"{type_path}.{problem.parameter}"
            try:
                source = configuration.origin(path)
            except KeyError:
                source = configuration.origin(type_path)
            violations.append(ConfigViolation(source, path, problem.reason))
        return tuple(violations)

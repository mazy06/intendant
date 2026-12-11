"""Cas d'usage : catalogue des types de document d'une UO."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from intendant.documents.application.errors import (
    InvalidDocumentTypesError,
    UnknownDocumentTypeError,
)
from intendant.documents.application.ports import DocumentTypeSource, FieldsChecker
from intendant.documents.domain.document_type import (
    DeclaredTypes,
    DocumentType,
    TypeProblem,
    read_document_types,
)

__all__ = ["CatalogView", "DeclaredTypes", "DocumentTypeCatalog"]


@dataclass(frozen=True, slots=True)
class CatalogView:
    types: tuple[DocumentType, ...]
    declared: DeclaredTypes

    def origin(self, type_name: str, parameter: str) -> str | None:
        return self.declared.origin(f"{type_name}.{parameter}")


@dataclass(frozen=True, slots=True)
class DocumentTypeCatalog:
    source: DocumentTypeSource
    fields: FieldsChecker

    def check(self, declared_types: DeclaredTypes) -> tuple[TypeProblem, ...]:
        """Problèmes de tous les types déclarés : règles du produit, limites de l'UO et
        JSON Schema des champs. Complexité : O(T x S) pour T types de schémas de taille S."""
        declared = declared_types.types
        _, problems = read_document_types(declared, declared_types.limits)
        schema_problems = [
            TypeProblem(name, "fields", reason)
            for name in sorted(declared)
            if isinstance(declared[name].get("fields"), Mapping)
            for reason in self.fields.schema_problems(declared[name]["fields"])
        ]
        return (*problems, *schema_problems)

    def types_for(self, org_unit: str) -> CatalogView:
        """Lève `InvalidDocumentTypesError` si un type de l'UO est invalide : aucun document
        n'est traité avec un catalogue partiellement faux."""
        declared = self._declared(org_unit)
        types, _ = read_document_types(declared.types, declared.limits)
        return CatalogView(types, declared)

    def check_document(
        self, org_unit: str, type_name: str, document: Mapping[str, Any]
    ) -> tuple[str, ...]:
        """Problèmes du document par rapport aux champs de son type ; vide s'il est conforme."""
        declared = self._declared(org_unit).types
        if type_name not in declared:
            raise UnknownDocumentTypeError(type_name, list(declared))
        return self.fields.document_problems(declared[type_name]["fields"], document)

    def _declared(self, org_unit: str) -> DeclaredTypes:
        declared = self.source.declared(org_unit)
        problems = self.check(declared)
        if problems:
            raise InvalidDocumentTypesError(org_unit, problems)
        return declared

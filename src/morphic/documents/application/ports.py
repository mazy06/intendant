"""Ports du contexte documents."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from morphic.documents.domain.document_type import DeclaredTypes


class DocumentTypeSource(Protocol):
    def declared(self, org_unit: str) -> DeclaredTypes:
        """Lève `DocumentsError` si l'UO est inconnue ou si son pack est invalide."""
        ...


class FieldsChecker(Protocol):
    """Vérifie le JSON Schema des champs d'un type, et un document contre ce schéma."""

    def schema_problems(self, schema: Mapping[str, Any]) -> tuple[str, ...]: ...

    def document_problems(
        self, schema: Mapping[str, Any], document: Mapping[str, Any]
    ) -> tuple[str, ...]:
        """Un message par champ en défaut, qui nomme le champ ; jamais sa valeur."""
        ...

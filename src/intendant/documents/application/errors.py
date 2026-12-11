"""Erreurs du contexte documents."""

from __future__ import annotations

from collections.abc import Sequence

from intendant.documents.domain.document_type import TypeProblem


class DocumentsError(Exception):
    """Erreur métier du contexte documents."""


class InvalidDocumentTypesError(DocumentsError):
    def __init__(self, org_unit: str, problems: Sequence[TypeProblem]) -> None:
        self.problems = tuple(problems)
        super().__init__(
            f"types de document invalides pour {org_unit or 'le groupe'}, "
            "voir `intendant pack validate`"
        )


class UnknownDocumentTypeError(DocumentsError):
    def __init__(self, name: str, known: Sequence[str]) -> None:
        super().__init__(f"type de document inconnu {name!r}, types déclarés : {sorted(known)}")


class ExtractionUnavailableError(DocumentsError):
    """Blocage d'extraction. Le motif est un code stable sans donnée source."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)

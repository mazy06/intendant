"""Chemin d'une unité organisationnelle dans l'arbre du pack."""

from __future__ import annotations

import re
from dataclasses import dataclass

_SEGMENT = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


class InvalidOrgUnitPathError(ValueError):
    """Chemin d'UO mal formé (segment vide, caractère interdit, tentative de remontée)."""


@dataclass(frozen=True, slots=True)
class OrgUnitPath:
    """Chemin d'UO depuis la racine du groupe, par exemple `exemple-france/bu-services`.

    La chaîne vide désigne le groupe lui-même.
    """

    value: str

    def __post_init__(self) -> None:
        # Le chemin sert aussi à trouver un fichier : un segment hors de [a-z0-9-]
        # permettrait de sortir du dossier du pack (« .. », « / » initial).
        if self.value and not all(_SEGMENT.fullmatch(s) for s in self.value.split("/")):
            raise InvalidOrgUnitPathError(f"Chemin d'UO invalide : {self.value!r}")

    @property
    def segments(self) -> tuple[str, ...]:
        return tuple(self.value.split("/")) if self.value else ()

    def contains(self, other: OrgUnitPath) -> bool:
        """L'UO elle-même ou une descendante ; le groupe contient toutes les UO."""
        return (
            not self.value or other.value == self.value or other.value.startswith(f"{self.value}/")
        )

    def lineage(self) -> tuple[OrgUnitPath, ...]:
        """Ancêtres puis l'UO elle-même, de la racine vers la feuille (racine exclue)."""
        parts = self.segments
        return tuple(OrgUnitPath("/".join(parts[: i + 1])) for i in range(len(parts)))

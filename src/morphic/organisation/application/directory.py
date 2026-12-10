"""Cas d'usage de l'annuaire : import d'un export, requêtes sur les membres."""

from __future__ import annotations

from dataclasses import dataclass

from morphic.organisation.application.errors import DirectoryNotImportedError, UnknownMemberError
from morphic.organisation.application.ports import (
    DirectoryRepository,
    DirectorySource,
    PackSource,
)
from morphic.organisation.domain.directory import Member, build_directory


@dataclass(frozen=True, slots=True)
class ImportReport:
    org_units: int
    users: int
    inactive: int
    unattached: int
    nested_groups_ignored: int
    changed: bool


@dataclass(frozen=True, slots=True)
class ImportDirectory:
    pack: PackSource
    repository: DirectoryRepository

    def execute(self, source: DirectorySource) -> ImportReport:
        """Construit l'annuaire et ne l'enregistre que s'il a changé (import idempotent).

        Un export incohérent lève `DirectoryImportError` avant toute écriture : l'annuaire
        précédent reste en place.
        """
        built = build_directory(source.read(), self.pack.directory_mappings())
        changed = self.repository.load() != built.directory
        if changed:
            self.repository.save(built.directory)
        return ImportReport(
            org_units=len(built.directory.org_units),
            users=len(built.directory.members),
            inactive=built.inactive,
            unattached=built.unattached,
            nested_groups_ignored=built.nested_groups_ignored,
            changed=changed,
        )


@dataclass(frozen=True, slots=True)
class DirectoryQueries:
    repository: DirectoryRepository

    def imported(self) -> bool:
        return self.repository.load() is not None

    def member(self, user_name: str) -> Member:
        """Lève `DirectoryNotImportedError`, ou `UnknownMemberError` sans recopier l'identifiant."""
        directory = self.repository.load()
        if directory is None:
            raise DirectoryNotImportedError(
                "aucun annuaire importé, lancer `morphic directory import`"
            )
        member = directory.member(user_name)
        if member is None:
            raise UnknownMemberError("aucun membre actif de l'annuaire avec cet identifiant")
        return member

"""Cas d'usage de l'annuaire : import d'un export, requêtes sur les membres."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from intendant.organisation.application.errors import (
    DirectoryNotImportedError,
    OrganisationError,
    UnknownMemberError,
)
from intendant.organisation.application.ports import (
    NO_TRACING,
    AuditTrail,
    DirectoryRepository,
    DirectorySource,
    PackSource,
    Tracer,
)
from intendant.organisation.domain.directory import (
    DirectoryImportError,
    GroupMapping,
    Member,
    build_directory,
)

IMPORT_ACTION = "directory.import"
MEMBER_READ_ACTION = "directory.member.read"
GROUP = ""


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
    audit: AuditTrail
    tracer: Tracer = NO_TRACING

    def execute(
        self, source: DirectorySource, *, additional_mappings: Sequence[GroupMapping] = ()
    ) -> ImportReport:
        """Construit l'annuaire et ne l'enregistre que s'il a changé (import idempotent).

        Un export incohérent lève `DirectoryImportError` avant toute écriture : l'annuaire
        précédent reste en place. Import accepté ou refusé, un événement d'audit est écrit,
        avec des compteurs seulement.
        """
        with self.tracer.span(IMPORT_ACTION, GROUP):
            try:
                report = self._import(source, additional_mappings)
            except DirectoryImportError as error:
                self._refused(len(error.problems))
                raise
            except OrganisationError:
                self._refused(1)
                raise
            self.audit.record(
                IMPORT_ACTION,
                GROUP,
                outcome="accepte",
                details={
                    "uo": report.org_units,
                    "utilisateurs": report.users,
                    "inactifs": report.inactive,
                    "sans_groupe": report.unattached,
                    "groupes_imbriques": report.nested_groups_ignored,
                    "modifie": int(report.changed),
                },
            )
            return report

    def _import(
        self, source: DirectorySource, additional_mappings: Sequence[GroupMapping]
    ) -> ImportReport:
        built = build_directory(
            source.read(), (*self.pack.directory_mappings(), *additional_mappings)
        )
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

    def _refused(self, problems: int) -> None:
        self.audit.record(IMPORT_ACTION, GROUP, outcome="refuse", details={"erreurs": problems})


@dataclass(frozen=True, slots=True)
class DirectoryQueries:
    repository: DirectoryRepository
    audit: AuditTrail
    tracer: Tracer = NO_TRACING

    def imported(self) -> bool:
        return self.repository.load() is not None

    def member(self, user_name: str) -> Member:
        """Lève `DirectoryNotImportedError`, ou `UnknownMemberError` sans recopier l'identifiant.

        Toute consultation est auditée ; l'événement porte l'UO de rattachement, jamais
        l'identifiant de connexion demandé.
        """
        with self.tracer.span(MEMBER_READ_ACTION, GROUP):
            directory = self.repository.load()
            if directory is None:
                raise DirectoryNotImportedError(
                    "aucun annuaire importé, lancer `intendant directory import`"
                )
            member = directory.member(user_name)
            if member is None:
                self.audit.record(MEMBER_READ_ACTION, GROUP, outcome="inconnu")
                raise UnknownMemberError("aucun membre actif de l'annuaire avec cet identifiant")
            self.audit.record(MEMBER_READ_ACTION, member.home.value, outcome="trouve")
            return member

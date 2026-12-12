"""Règles de périmètre et comparaison incrémentale du catalogue."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum


class Mode(StrEnum):
    STRICT = "strict"
    COMPLIANT = "conformes"


@dataclass(frozen=True)
class Document:
    id: str
    path: str
    title: str
    language: str
    unit: str | None
    groups: tuple[str, ...]
    text: str
    metadata: tuple[tuple[str, str | None], ...] = ()
    permission_problem: str | None = None


@dataclass(frozen=True)
class Group:
    unit: str | None
    readers: frozenset[str]
    nested: bool


@dataclass(frozen=True)
class Directory:
    units: frozenset[str]
    groups: Mapping[str, Group]


@dataclass(frozen=True)
class Finding:
    document: str
    reason: str
    group: str | None = None


@dataclass(frozen=True)
class Entry:
    document: Document
    readers: frozenset[str]


def review(document: Document, directory: Directory) -> tuple[Finding, ...]:
    if document.permission_problem:
        return (Finding(document.id, document.permission_problem),)
    if document.unit is not None and document.unit not in directory.units:
        return (Finding(document.id, "unite_inconnue"),)
    if not document.groups:
        return (Finding(document.id, "acl_vide"),)
    findings = []
    for name in document.groups:
        group = directory.groups.get(name)
        if group is None:
            findings.append(Finding(document.id, "groupe_inconnu", name))
        elif group.nested:
            findings.append(Finding(document.id, "groupe_imbrique", name))
        elif document.unit is not None and not _within(group.unit, document.unit):
            findings.append(Finding(document.id, "partage_hors_unite", name))
    return tuple(findings)


def _within(child: str | None, parent: str) -> bool:
    return child is not None and (child == parent or child.startswith(f"{parent}/"))


@dataclass(frozen=True)
class Revision:
    content: str
    access: str


@dataclass(frozen=True)
class Changes:
    added: tuple[str, ...] = ()
    edited: tuple[str, ...] = ()
    deleted: tuple[str, ...] = ()
    access_changed: tuple[str, ...] = ()

    @classmethod
    def between(cls, before: Mapping[str, Revision], after: Mapping[str, Revision]) -> Changes:
        common = sorted(before.keys() & after.keys())
        return cls(
            tuple(sorted(after.keys() - before.keys())),
            tuple(key for key in common if before[key].content != after[key].content),
            tuple(sorted(before.keys() - after.keys())),
            tuple(key for key in common if before[key].access != after[key].access),
        )

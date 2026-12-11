"""Ingestion des documents : sources d'une UO, type reconnu au contenu, bornes, empreinte.

Un document reçu n'est jamais interprété ici : on lit ses premiers octets pour reconnaître
son type, sa taille, et son nombre de pages (lu par un port, sans rendu). L'empreinte
(SHA-256 du contenu) identifie le document dans son UO : même contenu, même document.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

MIN_USEFUL_BYTES = 10_000  # en dessous : logo, signature d'email, pas un document
MEGABYTE = 1024 * 1024
DEFAULT_SOURCE_QUOTA = 100


class Mime(StrEnum):
    """Types admis, liste fixe du produit : documents et factures électroniques."""

    PDF = "application/pdf"
    XML = "application/xml"
    PNG = "image/png"
    JPEG = "image/jpeg"
    TIFF = "image/tiff"


_SIGNATURES = (
    (b"%PDF-", Mime.PDF),
    (b"\x89PNG\r\n\x1a\n", Mime.PNG),
    (b"\xff\xd8\xff", Mime.JPEG),
    (b"II*\x00", Mime.TIFF),
    (b"MM\x00*", Mime.TIFF),
)


def detect_mime(content: bytes) -> Mime | None:
    """Type reconnu à la signature du contenu, jamais à l'extension du nom."""
    for signature, mime in _SIGNATURES:
        if content.startswith(signature):
            return mime
    text = content.removeprefix(b"\xef\xbb\xbf").lstrip()
    if text.startswith(b"<?xml") or (text.startswith(b"<") and text[1:2].isalpha()):
        return Mime.XML
    return None


def fingerprint(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def hour_slot(instant: datetime) -> str:
    """Fenêtre du quota : l'heure UTC, `AAAAMMJJHH`."""
    return instant.strftime("%Y%m%d%H")


@dataclass(frozen=True, slots=True)
class IngestionLimits:
    max_bytes: int
    max_pages: int
    quota_per_hour: int

    @classmethod
    def from_config(cls, values: Mapping[str, Any]) -> IngestionLimits:
        return cls(
            max_bytes=int(values["max_size_mb"] * MEGABYTE),
            max_pages=int(values["max_pages"]),
            quota_per_hour=int(values["quota_per_hour"]),
        )


@dataclass(frozen=True, slots=True)
class IncomingFile:
    """Fichier relevé dans une source. `reference` : identifiant dans la source (nom de
    fichier, UID du message et rang de la pièce jointe) pour le classer ensuite."""

    source: str
    reference: str
    name: str
    content: bytes = field(repr=False)
    size: int | None = None  # taille annoncée par la source ; contenu vide s'il est trop gros
    sender: str = field(default="", repr=False)  # expéditeur d'un email, pour S17

    @property
    def declared_size(self) -> int:
        return max(len(self.content), self.size or 0)


Verdict = Literal["admis", "refuse", "ignore"]


@dataclass(frozen=True, slots=True)
class Screening:
    """`code` : raison sous forme d'identifiant, pour l'audit ; `reason` : pour l'humain."""

    verdict: Verdict
    reason: str = ""
    mime: Mime | None = None
    code: str = "admis"

    @classmethod
    def admitted(cls, mime: Mime) -> Screening:
        return cls("admis", "", mime)


def screen(file: IncomingFile, limits: IngestionLimits, pages: int | None) -> Screening:
    """Bornes vérifiées avant tout stockage, dans l'ordre ; la première franchie décide.
    `pages` : nombre de pages d'un PDF, `None` s'il n'a pas pu être lu (ou n'est pas un PDF)."""
    mime = detect_mime(file.content)
    is_pdf = mime is Mime.PDF
    rules: tuple[tuple[bool, Verdict, str, str], ...] = (
        (
            file.declared_size > limits.max_bytes,
            "refuse",
            f"taille au-delà de {limits.max_bytes} octets",
            "taille",
        ),
        (mime is None, "refuse", "type non admis", "type_non_admis"),
        (
            len(file.content) < MIN_USEFUL_BYTES,
            "ignore",
            "trop petit pour être un document",
            "trop_petit",
        ),
        (is_pdf and pages is None, "refuse", "PDF illisible", "pdf_illisible"),
        (
            is_pdf and (pages or 0) > limits.max_pages,
            "refuse",
            f"{pages} pages au-delà de {limits.max_pages}",
            "pages",
        ),
    )
    for crossed, verdict, reason, code in rules:
        if crossed:
            return Screening(verdict, reason, mime, code)
    return Screening("admis", "", mime)


class SourceKind(StrEnum):
    FOLDER = "dossier"
    IMAP = "imap"


_REQUIRED = {SourceKind.FOLDER: ("path",), SourceKind.IMAP: ("host", "user", "password")}


class InvalidSourceError(ValueError):
    """Source mal déclarée dans le pack."""


@dataclass(frozen=True, slots=True)
class SourceConfig:
    name: str
    kind: SourceKind
    settings: Mapping[str, Any]
    quota_per_hour: int = DEFAULT_SOURCE_QUOTA


def read_sources(declared: Mapping[str, Any]) -> tuple[SourceConfig, ...]:
    """Sources déclarées, triées par nom. Lève `InvalidSourceError` (première source fautive)."""
    return tuple(_source(name, declared[name]) for name in sorted(declared))


def _source(name: str, values: Mapping[str, Any]) -> SourceConfig:
    try:
        kind = SourceKind(str(values.get("kind")))
    except ValueError:
        raise InvalidSourceError(
            f"{name} : type de source inconnu {values.get('kind')!r}"
        ) from None
    missing = [key for key in _REQUIRED[kind] if key not in values]
    if missing:
        raise InvalidSourceError(f"{name} : paramètre obligatoire manquant : {', '.join(missing)}")
    quota = int(values.get("quota_per_hour", DEFAULT_SOURCE_QUOTA))
    settings = {k: v for k, v in values.items() if k not in {"kind", "quota_per_hour"}}
    return SourceConfig(name, kind, settings, quota)


@dataclass(frozen=True, slots=True)
class IngestionConfig:
    """Configuration d'ingestion d'une UO : bornes et sources (secrets déjà résolus)."""

    limits: IngestionLimits
    sources: tuple[SourceConfig, ...]


@dataclass(frozen=True, slots=True)
class IngestionJob:
    """Document admis et stocké, à traiter par le worker : l'UO, la source, l'empreinte, la
    clé de stockage, le type et l'expéditeur d'un email (métadonnée du traitement, jamais
    journalisée). Pas de nom de fichier."""

    org_unit: str
    source: str
    fingerprint: str
    key: str
    mime: str
    sender: str = field(default="", repr=False)


def storage_key(org_unit: str, digest: str) -> str:
    """Clé préfixée par l'UO : le stockage est cloisonné par UO."""
    return f"{org_unit}/{digest}"

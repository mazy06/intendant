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
from pathlib import PurePosixPath
from typing import Any, Literal

MIN_USEFUL_BYTES = 10_000  # image plus petite : logo, signature d'email, pas un document
MEGABYTE = 1024 * 1024
DEFAULT_SOURCE_QUOTA = 100


class Mime(StrEnum):
    """Types admis, liste fixe du produit : documents et factures électroniques."""

    PDF = "application/pdf"
    XML = "application/xml"
    PNG = "image/png"
    JPEG = "image/jpeg"
    TIFF = "image/tiff"

    @property
    def is_image(self) -> bool:
        return self in _IMAGES


# Seules les images ont une taille minimale : un PDF texte ou un XML de facture
# électronique pèse souvent 2 à 8 Ko (S15).
_IMAGES = frozenset({Mime.PNG, Mime.JPEG, Mime.TIFF})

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
            mime in _IMAGES and len(file.content) < MIN_USEFUL_BYTES,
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
    DRIVE = "google-drive"
    SHAREPOINT = "sharepoint"
    ONEDRIVE = "onedrive"
    SFTP = "sftp"


_TLS = ("implicite", "starttls")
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
    if kind not in _REQUIRED:
        raise InvalidSourceError(f"{name} : utilisez un profil de synchronisation distant.")
    missing = [key for key in _REQUIRED[kind] if key not in values]
    if missing:
        raise InvalidSourceError(f"{name} : paramètre obligatoire manquant : {', '.join(missing)}")
    if kind is SourceKind.IMAP and values.get("tls", "implicite") not in _TLS:
        raise InvalidSourceError(f"{name} : connexion IMAP chiffrée obligatoire")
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


GROUP_FILES = frozenset({"produit/defaults.yaml", "pack.yaml"})
DEPOSIT_ROOT = "depot"
# Une boîte IMAP désigne un serveur et un secret : réservée au groupe. Sans cela, une
# surcharge de BU pourrait envoyer le mot de passe d'une autre boîte à son propre serveur.
_MAILBOX_KEYS = frozenset({"host", "port", "tls", "user", "password", "mailbox"})


@dataclass(frozen=True, slots=True)
class SourceProblem:
    parameter: str  # `<source>.<clé>`
    file: str
    reason: str


def source_problems(
    values: Mapping[str, Any], origins: Mapping[str, str]
) -> tuple[SourceProblem, ...]:
    """Ce qu'une surcharge d'UO n'a pas le droit de déclarer dans une source.

    `values` et `origins` : paramètres sous `products.documents.sources`, chemin relatif
    (`depot.path`). Une UO peut déclarer un dossier, relatif au pack et sous
    `depot/<UO>/` ; tout le reste d'une boîte IMAP vient du groupe.
    """
    problems = []
    for parameter in sorted(origins):
        file = origins[parameter]
        if file in GROUP_FILES:
            continue
        key = parameter.rpartition(".")[2]
        value = values.get(parameter)
        if key in _MAILBOX_KEYS or (key == "kind" and value == SourceKind.IMAP.value):
            problems.append(SourceProblem(parameter, file, "boîte IMAP réservée au groupe"))
        elif key == "path" and not _inside_unit_deposit(str(value), _unit_of(file)):
            expected = "/".join((DEPOSIT_ROOT, _unit_of(file)))
            problems.append(
                SourceProblem(parameter, file, f"dossier d'une UO : relatif, sous {expected}/")
            )
    return tuple(problems)


def _unit_of(overlay: str) -> str:
    """`overlays/exemple-france/_entite.yaml` → `exemple-france`."""
    unit = overlay.removeprefix("overlays/").removesuffix(".yaml")
    return unit.removesuffix("/_entite")


def _inside_unit_deposit(path: str, unit: str) -> bool:
    parts = PurePosixPath(path).parts
    expected = (DEPOSIT_ROOT, *unit.split("/"))
    return (
        not PurePosixPath(path).is_absolute()
        and ".." not in parts
        and parts[: len(expected)] == expected
    )

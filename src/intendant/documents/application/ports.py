"""Ports du contexte documents."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Set
from contextlib import AbstractContextManager
from datetime import datetime
from typing import TYPE_CHECKING, Any, Literal, Protocol

from intendant.documents.domain.controls import DuplicateKey, SupplierAccount
from intendant.documents.domain.document_type import DeclaredTypes, DocumentType
from intendant.documents.domain.draft import SupplierDraft
from intendant.documents.domain.einvoice import ElectronicInvoice
from intendant.documents.domain.extraction import DEFAULT_EXTRACTION_CONTEXT, Box, ExtractionContext
from intendant.documents.domain.ingestion import (
    IncomingFile,
    IngestionConfig,
    IngestionJob,
    SourceConfig,
)
from intendant.documents.domain.supplier_memory import ApprovedSupplierExample

if TYPE_CHECKING:
    from intendant.documents.application.extraction import ExtractionReply

Settlement = Literal["traite", "refuse", "ignore", "attente"]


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

    def verified_document(
        self, schema: Mapping[str, Any], document: Mapping[str, Any]
    ) -> dict[str, Any] | None:
        """Écarte les propriétés invalides et renvoie le reste s'il respecte le schéma."""
        ...


class Clock(Protocol):
    def now(self) -> datetime:
        """Instant courant, en UTC."""
        ...


class IngestionConfigSource(Protocol):
    def for_unit(self, org_unit: str) -> IngestionConfig:
        """Bornes et sources de l'UO, secrets résolus. Lève `DocumentsError`."""
        ...


class SourceReader(Protocol):
    """Une source ouverte : on lit ses fichiers, on classe chacun, puis on la ferme."""

    def read(self) -> Iterable[IncomingFile]: ...

    def settle(self, file: IncomingFile, outcome: Settlement) -> None:
        """`traite` et `refuse`/`ignore` : le fichier quitte la source (ou est marqué) ;
        `attente` : il y reste, pour la relève suivante."""
        ...

    def close(self) -> None: ...


class SourceReaders(Protocol):
    def open(self, org_unit: str, source: SourceConfig, max_bytes: int) -> SourceReader:
        """Lève `OSError` si la source est injoignable. Un fichier de plus de `max_bytes`
        n'est pas chargé : son contenu est vide et sa taille annoncée (`IncomingFile.size`)."""
        ...


class PageCounter(Protocol):
    def pages(self, content: bytes) -> int | None:
        """Nombre de pages d'un PDF, sans rendu ; `None` s'il est illisible."""
        ...


class DocumentStore(Protocol):
    def put(self, key: str, content: bytes, mime: str) -> None:
        """Lève `OSError` si le stockage est indisponible."""
        ...

    def get(self, key: str) -> bytes:
        """Contenu stocké sous `key` ; `KeyError` s'il n'existe pas, `OSError` si le
        stockage est indisponible."""
        ...


class ElectronicInvoiceReader(Protocol):
    def read(self, content: bytes) -> ElectronicInvoice | None:
        """Facture électronique lue sans LLM, ou `None` si le document n'en est pas une.
        Lève `UnsafeXmlError` pour un XML piégé ou hors borne."""
        ...


class PdfText(Protocol):
    def text(self, content: bytes) -> str:
        """Texte visible d'un PDF, sans rendu ; vide s'il est illisible."""
        ...


class IngestionLedger(Protocol):
    """Empreintes déjà prises en charge et compteurs horaires, partagés entre relèves."""

    def claim(self, org_unit: str, fingerprint: str) -> bool:
        """Réserve l'empreinte dans l'UO ; `False` si elle l'était déjà (doublon). Atomique."""
        ...

    def release(self, org_unit: str, fingerprint: str) -> None: ...

    def reserve(
        self, org_unit: str, source: str, slot: str, source_quota: int, unit_quota: int
    ) -> bool:
        """Compte un document dans la fenêtre `slot` si la source et l'UO sont sous leur
        quota ; `False` sinon, sans rien compter. Atomique."""
        ...


class IngestionQueue(Protocol):
    def enqueue(self, job: IngestionJob) -> None:
        """Lève `OSError` si la file est indisponible."""
        ...


class IngestionAudit(Protocol):
    def record(self, action: str, org_unit: str, *, outcome: str, resource: str = "") -> None:
        """Ni contenu ni nom de fichier : `resource` vaut `<source>/<empreinte>`."""
        ...


class QuotaAlerts(Protocol):
    def quota_reached(self, org_unit: str, source: str) -> None: ...


class DocumentRunStarter(Protocol):
    def start(self, org_unit: str, inputs: dict[str, str]) -> str:
        """Démarre le traitement `document_recu` ; rend son identifiant."""
        ...


class PositionedDocument(Protocol):
    """Pages textuelles de l'original et coordonnées des citations attestées localement."""

    @property
    def pages(self) -> tuple[str, ...]: ...

    def locate(self, page: int, quote: str) -> tuple[Box, ...]:
        """Boîtes depuis le coin haut-gauche, en points PDF ou en pixels image."""
        ...


class PositionedReader(Protocol):
    def open(self, content: bytes) -> AbstractContextManager[PositionedDocument]:
        """Ouvre une source visuelle bornée. Lève ExtractionUnavailableError si inexploitable."""
        ...


class DocumentExtractionModel(Protocol):
    """Appels bornés de classification et d'extraction, via la passerelle du socle."""

    def classify(
        self, org_unit: str, pages: tuple[str, ...], types: tuple[DocumentType, ...]
    ) -> ExtractionReply: ...

    def extract(
        self,
        org_unit: str,
        pages: tuple[str, ...],
        document_type: DocumentType,
        *,
        context: ExtractionContext = DEFAULT_EXTRACTION_CONTEXT,
    ) -> ExtractionReply: ...


class SupplierMemory(Protocol):
    def approved_examples(
        self, org_unit: str, vat: str, document_type: str, fields: Set[str]
    ) -> tuple[ApprovedSupplierExample, ...]:
        """Repères approuvés pour cette UO exacte et ce type. Vide si indisponible."""
        ...


class DuplicateIndex(Protocol):
    def register(self, org_unit: str, reference: str, key: DuplicateKey) -> str | None:
        """Vérifie et indexe une pièce de façon atomique. Conserve le verdict au rejeu."""
        ...


class SupplierDirectory(Protocol):
    def bank_identity(self, org_unit: str, supplier: str) -> SupplierAccount | None:
        """L'IBAN référencé dans cette UO, éventuellement absent pour un fournisseur connu."""
        ...


class DraftDestination(Protocol):
    def save(self, unit: str, draft: SupplierDraft) -> str:
        """Retourne la référence existante ou celle créée, pour une clé unique."""
        ...

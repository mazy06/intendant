# DDD tactique en Python

Sommaire : 1. Value object · 2. Entité et agrégat · 3. Événements de domaine · 4. Service de domaine · 5. Port et dépôt · 6. Cas d'usage · 7. Adaptateur anti-corruption · 8. Quand ne pas faire de DDD

Conventions : `from __future__ import annotations`, `dataclass(frozen=True, slots=True)` pour les objets immuables, `Decimal` pour l'argent (jamais `float`), dates `datetime` avec fuseau UTC, horloge et générateur d'identifiants injectés pour des tests déterministes.

## 1. Value object
Immuable, comparé par valeur, valide dès sa construction : un objet invalide ne peut pas exister.

```python
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from plateforme.shared_kernel.errors import DomainError


class Currency(StrEnum):
    EUR = "EUR"
    USD = "USD"


class CurrencyMismatchError(DomainError):
    """Opération entre montants de devises différentes."""


@dataclass(frozen=True, slots=True)
class Money:
    amount: Decimal
    currency: Currency

    def __post_init__(self) -> None:
        if not self.amount.is_finite():
            raise DomainError("Le montant doit être un nombre fini.")
        if self.amount != self.amount.quantize(Decimal("0.01")):
            raise DomainError("Le montant a plus de deux décimales.")

    def __add__(self, other: Money) -> Money:
        if other.currency is not self.currency:
            raise CurrencyMismatchError(f"{self.currency} et {other.currency}")
        return Money(self.amount + other.amount, self.currency)


@dataclass(frozen=True, slots=True)
class ConfidenceScore:
    value: float

    def __post_init__(self) -> None:
        if not 0.0 <= self.value <= 1.0:
            raise DomainError("Le score de confiance doit être entre 0 et 1.")

    def meets(self, threshold: ConfidenceScore) -> bool:
        return self.value >= threshold.value
```

Candidats dans le projet : `Money`, `Iban`, `Siren`, `VatNumber`, `InvoiceNumber` (avec normalisation), `ConfidenceScore`, `OrgUnitId`, `DocumentId`.

## 2. Entité et agrégat
L'agrégat protège ses invariants et enregistre les événements. Les transitions d'état autorisées sont une table, pas une cascade de `if` (KISS, lisible, testable).

```python
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from plateforme.documents.domain.events import (
    DocumentEvent, DocumentExtracted, DocumentSentToReview, DocumentAutoValidated,
)
from plateforme.documents.domain.policy import AutomationPolicy
from plateforme.documents.domain.values import DocumentId, ExtractedFields
from plateforme.shared_kernel.errors import DomainError
from plateforme.shared_kernel.ids import OrgUnitId


class DocumentStatus(StrEnum):
    RECEIVED = "received"
    PENDING_REVIEW = "pending_review"
    VALIDATED = "validated"
    PUBLISHED = "published"
    REJECTED = "rejected"


_ALLOWED_TRANSITIONS: dict[DocumentStatus, frozenset[DocumentStatus]] = {
    DocumentStatus.RECEIVED: frozenset({DocumentStatus.PENDING_REVIEW, DocumentStatus.VALIDATED, DocumentStatus.REJECTED}),
    DocumentStatus.PENDING_REVIEW: frozenset({DocumentStatus.VALIDATED, DocumentStatus.REJECTED}),
    DocumentStatus.VALIDATED: frozenset({DocumentStatus.PUBLISHED}),
    DocumentStatus.PUBLISHED: frozenset(),
    DocumentStatus.REJECTED: frozenset(),
}


class InvalidTransitionError(DomainError):
    """Changement d'état interdit."""


@dataclass
class Document:
    """Racine d'agrégat : un document reçu et son cycle de traitement."""

    id: DocumentId
    org_unit_id: OrgUnitId
    status: DocumentStatus = DocumentStatus.RECEIVED
    fields: ExtractedFields | None = None
    _events: list[DocumentEvent] = field(default_factory=list, repr=False)

    def record_extraction(self, fields: ExtractedFields, policy: AutomationPolicy) -> None:
        """Enregistre l'extraction et décide du circuit : automatique ou validation humaine."""
        self.fields = fields
        self._events.append(DocumentExtracted(self.id, self.org_unit_id))
        decision = policy.evaluate(fields)
        if decision.automatic:
            self._move_to(DocumentStatus.VALIDATED)
            self._events.append(DocumentAutoValidated(self.id, self.org_unit_id))
        else:
            self._move_to(DocumentStatus.PENDING_REVIEW)
            self._events.append(DocumentSentToReview(self.id, self.org_unit_id, decision.reasons))

    def pull_events(self) -> list[DocumentEvent]:
        events, self._events = self._events, []
        return events

    def _move_to(self, target: DocumentStatus) -> None:
        if target not in _ALLOWED_TRANSITIONS[self.status]:
            raise InvalidTransitionError(f"{self.status} → {target}")
        self.status = target
```

L'`AutomationPolicy` est construite par le cas d'usage à partir de la **configuration effective de l'UO** (seuil, plafond, règles verrouillées). Le domaine ne lit jamais la configuration lui-même.

## 3. Événements de domaine
Faits passés, immuables, nommés au passé, sans dépendance technique.

```python
@dataclass(frozen=True, slots=True)
class DocumentSentToReview:
    document_id: DocumentId
    org_unit_id: OrgUnitId
    reasons: tuple[str, ...]
```
Le cas d'usage récupère `pull_events()` après sauvegarde et les publie via le port `EventPublisher`. Les abonnés (audit, gouvernance, notifications) vivent dans d'autres contextes ou dans le socle.

## 4. Service de domaine
Pour une règle qui concerne plusieurs objets et n'appartient naturellement à aucun : par exemple la détection de doublons sur un ensemble de factures. Fonction ou classe sans état, pure, sans IO.

## 5. Port et dépôt
```python
from typing import Protocol

class DocumentRepository(Protocol):
    def get(self, document_id: DocumentId) -> Document: ...
    def save(self, document: Document) -> None: ...
    def exists_with_fingerprint(self, org_unit_id: OrgUnitId, fingerprint: str) -> bool: ...
```
Le dépôt manipule des agrégats entiers, jamais des lignes de table. Les méthodes de requête sont nommées dans le langage métier.

## 6. Cas d'usage (couche application)
Orchestre : charge, appelle le domaine, sauvegarde, publie. Ne contient pas de règle métier.

```python
@dataclass(frozen=True, slots=True)
class ProcessDocument:
    documents: DocumentRepository
    extractor: FieldExtractor
    configs: EffectiveConfigProvider
    events: EventPublisher

    def __call__(self, command: ProcessDocumentCommand) -> DocumentStatus:
        document = self.documents.get(command.document_id)
        config = self.configs.for_org_unit(document.org_unit_id)
        fields = self.extractor.extract(document.id, config.document_type(command.document_type))
        document.record_extraction(fields, AutomationPolicy.from_config(config))
        self.documents.save(document)
        self.events.publish(document.pull_events())
        return document.status
```

## 7. Adaptateur anti-corruption
L'adaptateur Odoo connaît les champs Odoo ; le domaine ne les voit jamais. Toute la traduction est dans une fonction de mapping testée unitairement, plus la suite de contrat du port.

## 8. Quand ne pas faire de DDD
- Lecture de données pour un écran ou un rapport : un **modèle de lecture** simple (requête directe, DTO) suffit, sans passer par les agrégats (séparation commande / requête légère).
- Paramétrage pur (listes, mappings) : des structures de données validées par Pydantic suffisent.
- Si un « agrégat » n'a aucun invariant à protéger, c'est probablement un DTO.

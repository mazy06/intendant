# Design patterns : lesquels, quand, et quand s'abstenir

Règle générale : un pattern est une réponse à un problème. Si tu ne peux pas nommer le problème présent qu'il résout dans ce projet, ne l'introduis pas.

## Catalogue

| Pattern | Problème résolu ici | Où dans le projet | À éviter quand… |
|---|---|---|---|
| **Adapter** | Systèmes externes aux API différentes derrière un même port | Tous les connecteurs (`infrastructure/`) : Odoo, ERPNext, Zammad, LLM | Jamais à éviter pour un système externe : c'est la règle |
| **Repository** | Persister des agrégats sans exposer la base au domaine | Ports `*Repository` | Lecture pour un écran ou un rapport : requête directe (modèle de lecture) |
| **Strategy** | Plusieurs algorithmes interchangeables choisis par configuration | Évaluateurs (déterministe, LLM juge), règles de fusion par type de paramètre, mode d'intégration entrée / sortie | Une seule variante existe : une fonction suffit |
| **Registry + Factory** | Instancier l'adaptateur ou la stratégie à partir d'un nom dans le pack | `bootstrap/` : `erp: { type: erpnext }` → adaptateur ERPNext | Pour des objets du domaine simples : constructeur direct |
| **Specification** | Règles métier combinables et explicables | Éligibilité à la validation automatique : confiance ≥ seuil **et** montant ≤ plafond **et** pas de changement d'IBAN **et** pas de doublon | Une seule condition stable |
| **Pipeline / Chain of Responsibility** | Suite de contrôles indépendants, chacun pouvant ajouter un motif | Contrôles déterministes d'une facture ; garde-fous d'entrée et de sortie du LLM | Deux étapes fixes : appel séquentiel simple |
| **Decorator** | Ajouter un comportement transversal sans toucher l'objet | Autour du port LLM : nouvelles tentatives, cache, comptage des coûts, traces, budget | Comportement propre à un seul appel |
| **Composite** | Traiter un arbre et ses nœuds uniformément | Arbre des UO (configuration, droits, budgets hiérarchiques) | — |
| **State (table de transitions)** | Cycle de vie avec transitions interdites | Statut d'un document, d'une tâche de validation | Ne pas créer une classe par état : une table `dict[état, frozenset[état]]` suffit (KISS) |
| **Observer / événements de domaine** | Réagir à un fait sans coupler les contextes | Audit, gouvernance, notifications | Réaction dans le même agrégat : appel direct |
| **Anti-Corruption Layer** | Empêcher le modèle d'un système externe de contaminer le domaine | Mapping vers le modèle canonique dans chaque adaptateur | — |
| **Unit of Work** | Une transaction cohérente par cas d'usage | Couche application avec SQLAlchemy | Lecture seule |
| **Outbox** | Garantir qu'un événement ou une action externe n'est pas perdu après un crash | Webhooks sortants, publication de brouillons ERP | Événements internes non critiques : publication en mémoire |
| **Circuit Breaker** | Ne pas marteler un système en panne | Fournisseur LLM, ERP, outil de ticketing | Appels locaux |
| **Template Method** | — | **À éviter** : préférer la composition (Strategy) | Toujours, sauf hiérarchie très stable |
| **Singleton** | — | **À éviter** : état global, tests difficiles ; injecter une instance unique depuis `bootstrap/` | Toujours |
| **Builder** | Construire des données de test lisibles | `tests/builders/` | Code de production avec dataclasses simples |

## Exemples

### Specification avec explication
```python
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Rule(Generic[T]):
    """Règle métier nommée ; renvoie le motif d'échec ou None."""

    reason: str
    holds: Callable[[T], bool]

    def failure(self, candidate: T) -> str | None:
        return None if self.holds(candidate) else self.reason


def failed_reasons(rules: tuple[Rule[T], ...], candidate: T) -> tuple[str, ...]:
    """Évalue toutes les règles. O(r) pour r règles."""
    return tuple(reason for rule in rules if (reason := rule.failure(candidate)) is not None)
```
La politique d'automatisation construit ses règles depuis la configuration effective de l'UO ; les motifs d'échec alimentent la tâche de validation (« confiance insuffisante sur le montant », « changement d'IBAN »).

### Decorator autour du port LLM
```python
@dataclass(frozen=True, slots=True)
class CostTrackingLLM:
    """Decorator : comptabilise le coût de chaque appel par UO et produit."""

    inner: LLMPort
    ledger: CostLedger

    def structured(self, request: LLMRequest) -> LLMResponse:
        response = self.inner.structured(request)
        self.ledger.record(request.org_unit_id, request.product, response.usage)
        return response
```
Empilement dans `bootstrap/` : `Tracing(CostTracking(Retrying(AnthropicAdapter(...))))`. Chaque couche est testable seule.

### Registre d'adaptateurs
```python
ERP_ADAPTERS: dict[str, Callable[[ErpSettings], DraftInvoicePublisher]] = {
    "odoo": OdooPublisher.from_settings,
    "erpnext": ErpNextPublisher.from_settings,
}

def build_publisher(settings: ErpSettings) -> DraftInvoicePublisher:
    try:
        return ERP_ADAPTERS[settings.type](settings)
    except KeyError as exc:
        raise UnknownAdapterError(settings.type) from exc
```

## Signaux qu'un pattern manque
- `if/elif` sur un type de système, de client ou de BU dans le code métier → Strategy + Registry, ou configuration.
- Même `try/retry/log` copié autour de plusieurs appels → Decorator.
- Fonction de validation qui grossit à chaque story → Specification ou Pipeline.

## Signaux qu'un pattern est de trop
- Interface avec une seule implémentation et aucun point de variation prévu.
- Factory qui ne fait qu'appeler un constructeur.
- Hiérarchie de classes pour représenter des états ou des types qu'une énumération et une table décrivent.

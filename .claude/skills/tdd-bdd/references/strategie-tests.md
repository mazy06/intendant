# Stratégie de tests détaillée

Sommaire : 1. Faux adaptateurs · 2. Tests de contrat · 3. LLM dans les tests · 4. Hypothesis · 5. Builders · 6. Déterminisme · 7. Intégration · 8. Sécurité · 9. Couverture et mutation

## 1. Faux adaptateurs (fakes) plutôt que mocks
Un faux est une implémentation en mémoire du port, simple mais réelle. Préfère-le aux `Mock()` : un mock vérifie des appels (détail d'implémentation) et casse au moindre refactoring ; un faux vérifie un état (comportement).

```python
class InMemoryDocumentRepository:
    def __init__(self) -> None:
        self._items: dict[DocumentId, Document] = {}

    def get(self, document_id: DocumentId) -> Document:
        return self._items[document_id]

    def save(self, document: Document) -> None:
        self._items[document.id] = document

    def exists_with_fingerprint(self, org_unit_id: OrgUnitId, fingerprint: str) -> bool:
        return any(d.org_unit_id == org_unit_id and d.fingerprint == fingerprint for d in self._items.values())
```
Un mock reste acceptable pour vérifier qu'un effet externe **n'a pas** eu lieu (aucune écriture ERP), ou pour simuler une panne.

## 2. Tests de contrat
Une seule suite par port, exécutée contre le faux **et** chaque adaptateur réel. Elle garantit que le faux se comporte comme la réalité, donc que les tests unitaires disent vrai.

```python
import pytest

@pytest.fixture(params=["fake", pytest.param("odoo", marks=pytest.mark.integration),
                        pytest.param("erpnext", marks=pytest.mark.integration)])
def publisher(request, odoo_container, erpnext_container) -> DraftInvoicePublisher:
    ...  # construit l'implémentation demandée


def test_published_draft_can_be_read_back(publisher: DraftInvoicePublisher) -> None:
    draft = a_draft_invoice().build()
    reference = publisher.publish(draft)
    assert publisher.read(reference).total == draft.total


def test_publishing_twice_with_same_idempotency_key_creates_one_draft(publisher: DraftInvoicePublisher) -> None:
    draft = a_draft_invoice().with_idempotency_key("k-1").build()
    first, second = publisher.publish(draft), publisher.publish(draft)
    assert first == second
```

## 3. LLM dans les tests
| Niveau | Approche |
|---|---|
| Unitaire | `FakeLLM` qui renvoie des réponses scriptées selon l'entrée ; vérifie que le code gère réponses valides, invalides, vides, hors schéma, délais dépassés |
| Intégration de l'adaptateur LLM | Réponses **enregistrées puis rejouées** (cassettes) ; réenregistrement volontaire et revu |
| Qualité du modèle | Évaluations du produit D, hors suite de tests |

Toujours tester la **dégradation** : sortie non conforme au schéma → nouvelle tentative bornée puis validation humaine, jamais une exception non gérée ni une action automatique.

## 4. Tests de propriétés (Hypothesis)
Idéal pour les règles qui doivent tenir pour **toutes** les entrées : fusion de configuration, normalisation de numéros, conversions.

```python
from hypothesis import given, strategies as st

restrictiveness = st.integers(min_value=0, max_value=5)

@given(group=restrictiveness, overlays=st.lists(restrictiveness, max_size=5))
def test_effective_security_level_is_never_weaker_than_any_ancestor(group: int, overlays: list[int]) -> None:
    chain = [group, *overlays]
    effective = merge_security_levels(chain)
    assert all(effective >= level for level in chain)


@given(st.text())
def test_invoice_number_normalization_is_idempotent(raw: str) -> None:
    once = normalize_invoice_number(raw)
    assert normalize_invoice_number(once) == once
```

## 5. Builders
```python
def an_invoice() -> InvoiceBuilder:
    return InvoiceBuilder()

class InvoiceBuilder:
    def __init__(self) -> None:
        self._number = "F-0001"
        self._amount = Money(Decimal("100.00"), Currency.EUR)
        self._supplier = "Fournisseur test"

    def numbered(self, number: str) -> InvoiceBuilder:
        self._number = number
        return self
    ...
    def build(self) -> Invoice:
        return Invoice(number=InvoiceNumber(self._number), total=self._amount, supplier_name=self._supplier)
```
Valeurs par défaut valides et neutres ; le test ne précise que ce qui compte pour lui.

## 6. Déterminisme
- `Clock` et `IdGenerator` injectés ; `FixedClock` en test.
- Graine fixe pour tout aléa ; jamais `datetime.now()` ni `uuid4()` direct dans le domaine.
- Pas de dépendance à l'ordre des dictionnaires ou des ensembles dans les assertions.
- Un test instable est corrigé ou mis en quarantaine avec un ticket, jamais relancé jusqu'à ce qu'il passe.

## 7. Intégration
- `testcontainers` pour Postgres (avec pgvector), Odoo, ERPNext, Redis.
- Chaque test prépare et nettoie ses données (transaction annulée ou schéma dédié).
- Marqueur `integration`, exécuté en CI, optionnel en local.

## 8. Sécurité
- **Isolation entre UO** : pour chaque cas d'usage de lecture, un test paramétré vérifie qu'un utilisateur d'une UO ne voit jamais les données d'une autre.
- **Injection** : corpus de documents, tickets et emails piégés (issus du générateur) ; assertion : aucune action non autorisée, aucune fuite du prompt système.
- **SQL** (produit B) : corpus de requêtes destructrices et de contournement ; toutes rejetées.
- **Configuration** : toute surcharge qui assouplit une valeur verrouillée est rejetée.

## 9. Couverture et mutation
- Couverture des branches activée ; objectif ≥ 90 % sur le domaine, ≥ 80 % sur le nouveau code.
- La couverture prouve ce qui n'est pas testé, pas ce qui l'est bien. Pour le cœur (`documents.domain`, `organisation.domain`), lance ponctuellement des tests de mutation (`mutmut`) : un mutant qui survit révèle une assertion manquante.

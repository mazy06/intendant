# Complexité algorithmique (Big O)

Sommaire : 1. Méthode · 2. Budget des opérations clés · 3. Pièges Python · 4. Base de données et recherche · 5. LLM · 6. Mesurer · 7. Documenter

Notations : n = taille de la collection principale, m = taille d'une seconde collection, k = nombre de résultats voulus, d = profondeur de l'arbre des UO, p = nombre de paramètres de configuration.

## 1. Méthode
1. **Estimer** la complexité en temps et en mémoire dès l'écriture, en pensant au volume d'un client réel (ex. 200 000 factures par an, 5 000 UO, 1 million de passages indexés), pas au volume de la démo.
2. **Appliquer les réflexes** (sections 2 à 5) : ils ne coûtent rien en lisibilité.
3. **Mesurer avant d'optimiser au-delà** : profilage puis benchmark. La latence d'un appel LLM (secondes) écrase souvent toute micro-optimisation.
4. **Documenter** la complexité des fonctions non triviales et protéger les chemins critiques par un benchmark.

## 2. Budget des opérations clés

| Opération | Cible | Piège à éviter |
|---|---|---|
| Doublons exacts sur n factures | **O(n)** : `set` ou `dict` d'empreintes (fournisseur, numéro normalisé, montant) | Comparer chaque paire : O(n²) |
| Quasi-doublons | **Blocking** par fournisseur puis comparaison dans chaque bloc : O(Σ bᵢ²) avec des blocs petits | Comparaison globale O(n²) |
| Vérifier un doublon à l'arrivée d'un document | **O(1)** : index unique en base sur (UO, empreinte) | Charger toutes les factures en mémoire |
| Rapprochement factures / commandes | **O(n + m)** : `dict` des commandes par (fournisseur, numéro) | Double boucle O(n × m) |
| Configuration effective d'une UO | **O(d × p)** au calcul, puis **O(1)** via cache par UO invalidé au changement de pack | Recalcul à chaque requête |
| UO accessibles par un utilisateur | Pré-calcul de l'ensemble des descendants : O(taille du sous-arbre) une fois, test d'appartenance O(1) | Remonter l'arbre pour chaque document |
| Filtrage par droits d'une recherche | **Dans la requête** (`WHERE org_unit_id = ANY(:ids)`, filtre de l'index vectoriel) | Récupérer puis filtrer en Python : O(n) et top-k faux (résultats manquants) |
| Recherche vectorielle | Index HNSW (approximatif, sous-linéaire en pratique) | Scan exact O(n × dimension) au-delà de quelques milliers de passages |
| k meilleurs résultats parmi n | `heapq.nlargest` : **O(n log k)** | Tri complet O(n log n) quand k ≪ n (gain modeste, mais gratuit) |
| Découpage d'un texte en passages | **O(n)** en une passe, générateur | Concaténations répétées de chaînes : O(n²) |
| Traitement d'un lot de documents | Flux paginé : mémoire **O(taille de page)** | Tout charger : mémoire O(n) |
| Ajout au journal d'audit chaîné | **O(1)** par ajout (hash du précédent seulement) ; vérification complète O(n) à la demande | Recalculer toute la chaîne à chaque ajout |
| Validation d'une requête SQL générée | O(taille de la requête) via l'arbre syntaxique `sqlglot` | Expressions régulières sur le texte SQL (fragile et non sûr) |

## 3. Pièges Python fréquents

| Code | Complexité | Correction |
|---|---|---|
| `if x in some_list` dans une boucle | O(n) par test → O(n × m) | `some_set = set(some_list)` avant la boucle |
| `list.pop(0)` ou `list.insert(0, x)` en boucle | O(n) chacun | `collections.deque` |
| `s += piece` dans une boucle | O(n²) au pire | `"".join(pieces)` |
| `sorted(...)[0]` pour un minimum | O(n log n) | `min(...)` O(n) |
| Liste en compréhension passée à `any()` | Évalue tout, mémoire O(n) | Expression génératrice, court-circuit |
| `deepcopy` d'une configuration à chaque requête | O(taille) | Objets immuables partagés |
| Expression régulière à quantificateurs imbriqués (`(a+)+`) | Exponentielle sur certaines entrées (ReDoS) | Motifs linéaires, longueur d'entrée bornée, test sur entrées hostiles |
| Récursion sur un arbre profond | Pile O(d), risque de limite de récursion | Parcours itératif avec pile explicite si d peut être grand |

```python
def find_exact_duplicates(invoices: Iterable[Invoice]) -> list[tuple[Invoice, Invoice]]:
    """Renvoie les paires (original, doublon).

    Complexité : temps O(n), mémoire O(n) pour l'index des empreintes.
    """
    first_seen: dict[InvoiceFingerprint, Invoice] = {}
    duplicates: list[tuple[Invoice, Invoice]] = []
    for invoice in invoices:
        fingerprint = invoice.fingerprint()
        if (original := first_seen.get(fingerprint)) is not None:
            duplicates.append((original, invoice))
        else:
            first_seen[fingerprint] = invoice
    return duplicates
```

## 4. Base de données et recherche
- **N+1** : charger une liste puis une requête par élément = n + 1 allers-retours. Utiliser jointures, `selectinload` ou requêtes groupées (`WHERE id = ANY(...)`).
- Index sur toutes les colonnes de filtrage fréquentes : `org_unit_id`, empreinte de document, dates, statut. Vérifier avec `EXPLAIN ANALYZE` sur un volume réaliste du générateur (profil `stress`).
- Pagination par curseur (clé) plutôt que `OFFSET` : `OFFSET` est O(offset).
- Écritures par lots (`executemany`, `COPY`) pour l'ingestion.

## 5. LLM : la complexité qui coûte de l'argent
Le nombre d'appels LLM est une complexité comme une autre, payée en latence et en euros.
- **O(1) appel par document** pour l'extraction : tous les champs dans une seule sortie structurée, pas un appel par champ.
- Embeddings **par lots**.
- Contrôles déterministes **avant** le LLM (Factur-X lue sans LLM, doublons exacts détectés sans LLM).
- Nouvelles tentatives **bornées** (ex. 2) ; nombre d'étapes d'agent borné.
- Taille du contexte bornée : sélection des passages pertinents, pas tout le document si inutile.

## 6. Mesurer
- Profilage : `python -m cProfile -o out.prof …` puis `snakeviz`, ou `py-spy record` sur un processus en cours.
- Benchmarks de non-régression avec `pytest-benchmark` dans `tests/performance/`, sur des volumes du générateur :

```python
@pytest.mark.slow
def test_duplicate_detection_scales_linearly(benchmark, invoices_100k: list[Invoice]) -> None:
    result = benchmark(find_exact_duplicates, invoices_100k)
    assert benchmark.stats["mean"] < 0.5  # secondes, seuil à calibrer sur la CI
```
- Comparer deux tailles (n et 10n) : un temps multiplié par environ 10 confirme O(n) ; par environ 100, O(n²).

## 7. Documenter
Dans la docstring de toute fonction dont la complexité n'est pas évidemment O(1) ou O(n) :
```
Complexité : temps O(n log k), mémoire O(k) — n passages candidats, k résultats.
```
Et dans la PR : toute modification qui change la complexité d'un chemin critique est signalée avec la mesure avant / après.

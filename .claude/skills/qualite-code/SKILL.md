---
name: qualite-code
description: Règles d'écriture et de refactoring du code Python de la plateforme d'agents IA - principes SOLID, clean code, KISS et YAGNI, conventions Python typé, choix des design patterns au bon moment (adapter, strategy, specification, decorator, registry, pipeline, outbox…) et complexité algorithmique Big O en temps et en mémoire. Utilise ce skill chaque fois que tu écris, relis ou refactores du code dans ce projet, que tu hésites sur une structure de classes, une abstraction ou un pattern, qu'une fonction devient longue ou complexe, qu'un traitement porte sur des collections (factures, documents, UO, lignes, tickets) ou qu'une revue de code est demandée - même si l'utilisateur ne parle pas de qualité ou de performance.
---

# Qualité du code

## Ordre de priorité
Quand deux principes semblent s'opposer, applique cet ordre :
1. **Correct et sûr** (tests verts, sécurité, invariants).
2. **Simple (KISS)** : la solution la plus simple qui satisfait les tests et la fiche produit.
3. **Lisible** : un autre développeur comprend en une lecture.
4. **Découplé (SOLID)** là où un point de variation **existe** (client, BU, système externe).
5. **Performant** là où la mesure ou la complexité le justifie.

Un pattern ou une abstraction qui ne sert aucun besoin présent est un coût, pas une qualité (YAGNI). Le bon moment pour abstraire est la **deuxième variante réelle** ou un point d'extension explicitement prévu par la fiche produit (connecteurs, types de documents, modes d'intégration).

## SOLID appliqué au projet

| Principe | Signification | Dans ce projet |
|---|---|---|
| **S** Responsabilité unique | Une raison de changer par module ou classe | L'adaptateur Odoo traduit ; il ne décide pas s'il faut valider. La politique d'automatisation décide ; elle ne parle pas à Odoo. |
| **O** Ouvert / fermé | Étendre sans modifier | Un nouvel ERP = un nouvel adaptateur enregistré dans le registre ; aucun `if erp == "sap"` dans le métier. |
| **L** Substitution de Liskov | Toute implémentation respecte le contrat du port | Garanti par la suite de tests de contrat commune au faux et aux adaptateurs réels. Un adaptateur sans capacité d'écriture la **déclare** au lieu de lever une exception surprise. |
| **I** Ségrégation des interfaces | Ports petits et ciblés | `InvoiceReader` et `DraftInvoicePublisher` séparés : un client en lecture seule n'implémente pas l'écriture. |
| **D** Inversion des dépendances | Le métier dépend d'abstractions | Ports en `typing.Protocol` dans `application/` ; implémentations injectées depuis `bootstrap/`. |

## Clean code : règles concrètes

### Noms
- Langage métier du glossaire (`architecture-ddd`) ; un concept = un nom dans tout le code.
- Fonctions : verbe + complément (`detect_duplicates`, `resolve_effective_config`). Booléens : `is_`, `has_`, `can_`.
- Pas d'abréviations obscures, pas de `data`, `info`, `manager`, `utils` fourre-tout.

### Fonctions
- Une fonction fait une chose, à un seul niveau d'abstraction.
- Courte : vise moins de 20 lignes ; complexité cyclomatique ≤ 10, cognitive ≤ 15.
- Au plus 4 ou 5 paramètres ; au-delà, un objet paramètre (dataclass).
- **Pas d'argument booléen** qui change le comportement (`process(doc, True)`) : deux fonctions ou une énumération.
- Retours anticipés (guard clauses) plutôt que `if` imbriqués.
- Séparation commande / requête : une fonction modifie un état **ou** renvoie une information.

### Erreurs
- Exceptions métier typées (`DomainError` et dérivées) ; jamais de `except Exception: pass`.
- Capturer au bon niveau : les adaptateurs traduisent les erreurs techniques en erreurs du port ; les entrypoints traduisent en réponses HTTP ou CLI.
- Pas de `None` pour signaler une erreur ; `None` signifie « absent », documenté par le type.

### Données et typage
- Annotations partout, `mypy --strict`. Pas de `Any` sauf aux frontières, justifié.
- Immuable par défaut : `@dataclass(frozen=True, slots=True)`, `tuple`, `frozenset`.
- `Decimal` pour l'argent, `datetime` avec fuseau UTC, `pathlib.Path`, `enum.StrEnum`.
- Pydantic aux frontières (API, configuration, sorties structurées du LLM) ; dataclasses dans le domaine.
- Aucune valeur magique : les seuils et plafonds viennent de la configuration effective ; les constantes techniques sont nommées.

### Commentaires et docstrings
- Le code dit **quoi** ; un commentaire dit **pourquoi** (contrainte métier, choix non évident).
- Docstring sur les API publiques, les ports et les algorithmes non triviaux, avec leur complexité.
- Pas de code commenté : l'historique est dans Git.

### Structure
- Composition plutôt qu'héritage ; héritage limité aux hiérarchies d'exceptions et aux `Protocol`.
- Pas de singleton ni d'état global : injection par constructeur.
- Fonctions pures dans le domaine ; effets de bord aux bords.

## Design patterns
Le catalogue des patterns utiles **dans ce projet**, avec quand les utiliser et quand les éviter : [references/design-patterns.md](references/design-patterns.md). Consulte-le avant d'introduire une abstraction ; nomme le pattern dans la docstring ou la PR quand tu en utilises un, pour que l'intention soit lisible.

## Complexité algorithmique (Big O)
Les traitements du projet portent sur des collections qui grossissent avec le client (documents, factures, UO, lignes de données, passages indexés). Une double boucle invisible sur 100 factures de démo devient une panne chez un client à 200 000 factures. Le budget de complexité des opérations clés, les pièges fréquents et la méthode de mesure sont dans [references/complexite-big-o.md](references/complexite-big-o.md).

Réflexes systématiques :
- Recherche d'appartenance dans une boucle → `set` ou `dict`, pas `list`.
- Jointure de deux collections → index par clé, O(n + m), pas O(n × m).
- Filtrage par droits ou par UO → dans la requête (SQL, index vectoriel), pas en Python après coup.
- Gros volumes → générateurs et pagination, mémoire bornée.
- Appels LLM → un nombre borné par unité métier, regroupés quand c'est possible.
- Mesurer avant d'optimiser au-delà de ces réflexes : la latence du LLM domine souvent tout le reste.

## Checklist de revue
- [ ] Le code fait-il exactement ce que demandent les tests, ni plus ni moins (YAGNI) ?
- [ ] Chaque classe ou module a-t-il une seule raison de changer ?
- [ ] Ce qui varie par client ou BU passe-t-il par la configuration ou un adaptateur ?
- [ ] Les noms sont-ils ceux du glossaire ?
- [ ] Les fonctions sont-elles courtes, sans argument booléen, avec des retours anticipés ?
- [ ] Les erreurs sont-elles typées et gérées au bon niveau ?
- [ ] Un pattern introduit répond-il à un besoin présent et est-il nommé ?
- [ ] La complexité des boucles sur des collections est-elle connue et acceptable ?
- [ ] Pas de duplication de logique métier (une règle à un seul endroit) ?

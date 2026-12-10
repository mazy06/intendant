---
name: tdd-bdd
description: Tests de la plateforme d'agents IA en TDD (rouge, vert, refactoring) et BDD (Gherkin en français avec pytest-bdd) - pyramide de tests, faux adaptateurs, tests de contrat des ports, tests de propriétés avec Hypothesis, tests avec LLM simulés ou rejoués, tests de sécurité et multi-BU, distinction entre tests et évaluations LLM. Utilise ce skill avant d'écrire tout code de production dans ce projet, pour écrire ou corriger un test, transformer des critères d'acceptation en scénarios, reproduire un bug, tester un connecteur ou un appel LLM, ou quand un test est lent, fragile ou non déterministe - même si l'utilisateur demande seulement d'implémenter une fonctionnalité.
---

# TDD et BDD

## Pourquoi
- **TDD** : le test écrit d'abord force une conception testable (dépendances injectées, fonctions pures) et prouve que chaque ligne sert un comportement voulu. Dans un projet décliné chez plusieurs clients, c'est le filet qui permet de changer un adaptateur sans casser le métier.
- **BDD** : les critères d'acceptation des fiches produits deviennent des scénarios exécutables en français, lisibles par un interlocuteur métier. C'est aussi un excellent support de démo en entretien FDE.

## Le cycle

```
Critère d'acceptation
  └─► Scénario Gherkin (échoue)                       ← BDD, boucle externe
        └─► Test unitaire du plus petit comportement (rouge)   ← TDD, boucle interne
              └─► Code minimal (vert)
                    └─► Refactoring (tests toujours verts)
        └─► … jusqu'à ce que le scénario passe
```

Règles de la boucle interne :
1. **Rouge** : écris un seul test, lance-le, vérifie qu'il échoue **pour la bonne raison** (assertion, pas erreur d'import). Pour un nouveau module ou un adaptateur, crée d'abord la classe ou la fonction avec sa signature et un corps `raise NotImplementedError` : le test échoue alors sur le comportement, pas sur l'import. Écrire tous les tests d'un adaptateur d'un coup puis tout le code n'est pas du TDD ; si tu procèdes par lots, dis-le dans le bilan.
2. **Vert** : écris le code le plus simple qui le fait passer, même naïf.
3. **Refactoring** : améliore noms, structure, complexité, sans ajouter de comportement. Les tests restent verts à chaque étape.
4. Petits pas : quelques minutes par cycle. Si un cycle dure plus de 20 minutes, le pas était trop grand : reviens en arrière et découpe.

Montre le cycle à l'utilisateur : indique le test écrit, le résultat rouge, puis le vert. Ne prétends pas avoir fait du TDD si le test a été écrit après le code.

## Pyramide et organisation

```
tests/
├── unit/              # domaine et application, sans IO, < 10 ms par test    (la majorité)
├── contract/          # suite partagée par port : faux + adaptateurs réels
├── integration/       # adaptateurs réels en conteneurs (Postgres, Odoo, ERPNext) via testcontainers
├── bdd/
│   ├── features/      # fichiers .feature en français, un par capacité
│   └── steps/         # définitions d'étapes, appellent la couche application
├── architecture/      # tests grimp (skill controles-qualite)
├── security/          # injection de prompt, isolation entre UO, SQL destructeur
├── performance/       # pytest-benchmark sur les chemins critiques
├── fakes/             # faux adaptateurs en mémoire, un par port
└── builders/          # constructeurs de données de test
```

Marqueurs pytest : `unit`, `contract`, `integration`, `bdd`, `security`, `slow`. La commande par défaut ne lance pas `integration` ni `slow`.

Détail de la stratégie (faux, contrats, LLM, Hypothesis, données, déterminisme) : [references/strategie-tests.md](references/strategie-tests.md).

## BDD en bref
- Scénarios en français : `# language: fr` en tête du fichier (`Fonctionnalité`, `Scénario`, `Étant donné`, `Quand`, `Alors`, `Et`). Vérifie à l'installation que la version de `pytest-bdd` retenue gère la langue ; sinon garde les mots-clés anglais et le texte en français.
- **Déclaratif, pas impératif** : « Quand la facture est traitée », pas « Quand je clique sur le bouton Valider ».
- Les étapes appellent la **couche application** avec des faux adaptateurs ; l'interface n'est testée qu'à travers quelques scénarios de bout en bout.
- Étiquettes : `@produit-a`, `@noyau`, `@multi-bu`, `@securite`, `@regression`.
- Exemples complets et règles d'écriture : [references/bdd-gherkin.md](references/bdd-gherkin.md).

## Ce qui est testé où

| Comportement | Niveau de test |
|---|---|
| Règle métier, invariant, calcul | Unitaire domaine |
| Orchestration d'un cas d'usage | Unitaire application avec faux |
| Fusion de configuration, « le plus restrictif l'emporte » | Unitaire + Hypothesis |
| Traduction vers un système externe | Unitaire du mapping + contrat |
| Comportement réel d'Odoo, ERPNext, Postgres | Intégration (conteneurs) |
| Critère d'acceptation d'une story | BDD |
| Isolation entre UO, injection de prompt | Sécurité (dédiés) + BDD `@securite` |
| Qualité des sorties d'un LLM | **Évaluations** du produit D, pas les tests |
| Temps d'exécution des chemins critiques | Performance |

## Cas limites à chercher à chaque fois
Le cas nominal est rarement celui qui casse en production. Avant de déclarer un comportement fini, demande-toi pour chacun de ces cas s'il s'applique, puis écris le test ou note pourquoi il ne s'applique pas :

| Cas | Pourquoi il compte ici | Exemple |
|---|---|---|
| Donnée manquante ou illisible | L'extraction par LLM ou OCR laisse des champs vides | Facture sans numéro : verdict « non vérifiable », validation humaine, jamais « unique » par défaut |
| Rejeu du même message | Webhooks, files et utilisateurs renvoient deux fois | Republier la même facture ne crée pas un deuxième brouillon |
| Deux traitements simultanés | Plusieurs workers Arq traitent en parallèle | Deux réceptions de la même facture : une seule est jugée unique (contrainte unique en base, verrou, ou relecture après conflit) |
| Autre UO | Le cloisonnement est la promesse multi-BU | La même facture dans une autre BU n'est ni visible ni comparée |
| Valeurs aux bornes | Les seuils de configuration sont des comparaisons | Montant égal au plafond, seuil à 0, liste vide |
| Texte international | Clients FR et DE, saisies hétérogènes | Accents, « ß », espaces insécables, tirets Unicode |
| Échec du système externe | ERP, ticketing et LLM tombent ou répondent mal | Délai dépassé, 409, 5xx : erreur métier claire, sans recopier le message brut du serveur |

Quand un cas est réel mais hors de la story, ne le traite pas en silence et ne l'oublie pas : écris-le dans la dette du bilan avec la solution envisagée.

## Tests et évaluations : ne pas confondre
Les tests vérifient du code déterministe et passent à 100 %. Les évaluations mesurent la qualité d'un modèle sur un jeu de référence avec un seuil (par exemple 95 % de précision). Un test qui appelle un vrai LLM est lent, coûteux et instable : simule le LLM dans les tests, mesure le LLM dans les évaluations.

## Qualités d'un bon test
- **Un comportement par test**, nom qui le décrit : `test_invoice_with_same_supplier_and_number_is_suspected_duplicate`.
- Structure **Arrange, Act, Assert** visible.
- **Déterministe** : horloge, identifiants et aléa injectés ; aucun accès réseau en unitaire.
- **Indépendant** : aucun ordre d'exécution requis, aucun état partagé.
- Teste le **comportement public**, pas les détails internes : un refactoring ne doit pas casser les tests.
- Pas de logique (boucles, `if`) dans le test ; utilise `pytest.mark.parametrize`.
- Les données viennent de **builders** lisibles, pas de dictionnaires copiés-collés.

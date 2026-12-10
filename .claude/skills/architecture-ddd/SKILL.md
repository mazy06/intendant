---
name: architecture-ddd
description: Architecture de la plateforme d'agents IA - monolithe modulaire, architecture hexagonale (ports et adaptateurs) par contexte métier, Domain-Driven Design (bounded contexts, agrégats, value objects, événements de domaine, couche anti-corruption), règles de dépendance et ADR. Utilise ce skill dès qu'il faut décider où placer du code, créer un module, un port, un adaptateur ou un connecteur (ERP, ticketing, GED, LLM), modéliser une entité ou une règle métier, faire communiquer deux produits, nommer des concepts métier, ou justifier un choix d'architecture - même si l'utilisateur dit seulement « ajoute une classe », « crée un service » ou « branche Odoo ».
---

# Architecture et DDD

## Le choix : monolithe modulaire + hexagonal par contexte + DDD là où le métier est riche

Le raisonnement complet est dans [references/choix-architecture.md](references/choix-architecture.md) (ADR-001). En bref :
- **Monolithe modulaire** : un seul déploiement (`docker compose up`, on-prem possible), un seul développeur, pas de latence réseau interne. Les frontières entre contextes sont imposées par des tests d'architecture, ce qui permet d'extraire un contexte en service plus tard si un vrai besoin apparaît.
- **Hexagonal (ports et adaptateurs)** : le cœur du projet est de brancher des systèmes différents selon le client et la BU (Odoo ou ERPNext, Zammad ou ServiceNow, Claude ou un modèle local). Les ports isolent le métier de ces systèmes ; un nouveau client = un nouvel adaptateur, pas une modification du domaine.
- **DDD tactique seulement là où la complexité le justifie** (KISS) : riche dans `documents`, `organisation`, `gouvernance` ; plus léger dans `donnees` où l'essentiel est une couche sémantique et de la validation.

## Arborescence

```
src/plateforme/
├── shared_kernel/          # types partagés minimes : identifiants, Money, OrgUnitId, erreurs de base, Clock
├── socle/                  # services techniques génériques : passerelle LLM, audit, traces, file de tâches
├── organisation/           # UO, configuration hiérarchique, annuaire
├── documents/              # produit A
├── donnees/                # produit B
├── connaissances/          # produit C
├── gouvernance/            # produit D
└── bootstrap/              # racine de composition : instancie et câble les adaptateurs

frontend/                   # application Angular (TypeScript), à la racine du dépôt, hors du paquet Python
```

Chaque contexte métier a la même structure :
```
documents/
├── public.py               # API publique du contexte : façade, DTO, événements publiés
├── domain/                 # entités, value objects, agrégats, événements, services de domaine. Python pur.
├── application/            # cas d'usage (commandes, requêtes), ports (Protocol), DTO internes
├── infrastructure/         # adaptateurs : ERP, OCR, LLM, dépôts SQL, implémentant les ports
│   └── orchestration/      # graphes LangGraph : nœuds minces qui appellent les cas d'usage
└── entrypoints/            # routes FastAPI, commandes CLI, consommateurs d'événements
```

## Règles de dépendance (vérifiées automatiquement)

| Depuis | Peut importer | Ne doit jamais importer |
|---|---|---|
| `domain` | `domain` du même contexte, `shared_kernel`, bibliothèque standard | frameworks (FastAPI, SQLAlchemy, Pydantic, httpx, SDK LLM, LangGraph, LangChain), `socle`, autres couches, autres contextes |
| `application` | `domain`, `shared_kernel`, `public` d'autres contextes | `infrastructure`, `entrypoints`, frameworks d'infrastructure, LangGraph |
| `infrastructure` | `application` (pour implémenter les ports), `domain`, `socle`, bibliothèques externes | `entrypoints` |
| `entrypoints` | `application`, `public`, FastAPI / Typer | `infrastructure` (les adaptateurs arrivent par injection), LangGraph |
| `bootstrap` | tout | — |
| un contexte | uniquement `autre_contexte.public` | `domain`, `application`, `infrastructure` d'un autre contexte |

Pourquoi : si le domaine importe un framework, il devient impossible à tester vite et à réutiliser chez un client qui impose un autre système. Si un contexte importe les entrailles d'un autre, les produits deviennent indissociables et on perd la possibilité de les activer séparément par BU.

Ces règles sont vérifiées par `import-linter` et des tests `grimp` (skill `controles-qualite`). Si une tâche semble exiger de les enfreindre, rédige un ADR avec [assets/adr-template.md](assets/adr-template.md) au lieu de contourner.

## Orchestration avec LangGraph

Les enchaînements d'étapes sont des graphes LangGraph (décision D2), mais LangGraph reste un détail d'infrastructure : le jour où il change d'API ou où un client impose autre chose, seul `infrastructure/orchestration/` bouge.

- **Où :** les graphes vivent dans `<contexte>/infrastructure/orchestration/`. L'état du graphe y est défini aussi (TypedDict ou modèle Pydantic), jamais dans le domaine.
- **Nœuds minces :** un nœud traduit l'état du graphe en commande, appelle un cas d'usage de `application/`, puis range le résultat dans l'état. Aucune règle métier dans un nœud : si un `if` parle de montant, de seuil ou d'UO, il appartient au domaine ou à la configuration.
- **Validation humaine :** le nœud appelle `interrupt()` ; la reprise passe par un port `WorkflowRunner` (`start`, `resume`) déclaré dans `application/ports.py` et implémenté dans l'orchestration. Les entrypoints n'appellent que ce port.
- **Persistance :** checkpointer Postgres fourni par le `socle` ; l'identifiant de fil est l'identifiant du `Run`, pour relier traces, coûts et audit.
- **Appels aux modèles :** toujours via la passerelle LLM du `socle`, jamais via les classes de modèles de LangChain (`langchain_openai`, `langchain_anthropic`…), sinon le routage par UO, les budgets et le modèle local sont contournés.
- **Tests :** les cas d'usage se testent sans LangGraph (faux adaptateurs). Le graphe a ses propres tests, peu nombreux : routage entre nœuds, pause et reprise, avec le checkpointer en mémoire.

## Interface Angular

L'interface est une application Angular séparée (décision D5). Elle est un client de l'API, au même titre qu'un agent externe passant par MCP.

- **Aucune règle métier dans le front :** il affiche, saisit et envoie. Un calcul de TVA, un seuil de validation ou un choix d'UO dans un composant finirait par diverger de la règle côté serveur.
- **Les droits se vérifient dans l'API, jamais seulement dans le navigateur :** le front peut masquer un bouton, mais l'API refuse l'action pour un utilisateur qui n'en a pas le droit. Un test d'API le prouve pour chaque action sensible.
- **Contrat unique :** le client TypeScript est **généré** depuis l'OpenAPI de FastAPI (les entrypoints) ; on ne l'écrit pas à la main. Un changement d'API casse la compilation du front au lieu de casser l'utilisateur.
- **Organisation :** un dossier par contexte métier dans `frontend/src/app/` (`documents/`, `connaissances/`…), qui n'appelle que le client généré de son contexte ; composants autonomes (standalone) ; une seule bibliothèque de composants.
- **Connexion :** OIDC avec PKCE ; le jeton n'est jamais stocké en `localStorage`.

## Ports et adaptateurs

- Un **port** est un `typing.Protocol` déclaré dans `application/ports.py`, exprimé dans le langage métier (`DraftInvoicePublisher.publish(draft)`, pas `OdooClient.create_record(...)`).
- Un **adaptateur** vit dans `infrastructure/`, implémente le port, traduit vers le système externe et ne laisse jamais fuiter ses types dans le domaine : c'est la **couche anti-corruption**. Il mappe vers le modèle canonique (`Invoice`, `Supplier`…).
- Chaque adaptateur **déclare ses capacités** (lecture, écriture, événements temps réel…) ; le cas d'usage vérifie la capacité au lieu de supposer.
- Chaque port a un **faux en mémoire** dans `tests/fakes/` et une **suite de tests de contrat** partagée par le faux et les adaptateurs réels.
- Le choix de l'adaptateur selon l'UO se fait dans `bootstrap/` via un registre lu depuis la configuration effective, jamais par des `if client == ...` dans le code métier.

## DDD : où regarder
- Contextes, carte des relations et **glossaire du langage métier** (termes français ↔ identifiants anglais) : [references/contextes-et-langage.md](references/contextes-et-langage.md). Consulte le glossaire avant de nommer une classe.
- Patterns tactiques avec exemples Python (value object, agrégat, événement, dépôt, service de domaine, cas d'usage) : [references/ddd-tactique.md](references/ddd-tactique.md).

## Règles d'or du modèle
1. **Code en anglais, métier en français** : identifiants en anglais selon le glossaire ; scénarios BDD, docs et messages utilisateur en français.
2. **Invariants dans l'agrégat** : une règle métier qui doit toujours être vraie est vérifiée par la racine d'agrégat, pas par l'appelant.
3. **Petits agrégats, références par identifiant** : un agrégat ne contient pas un autre agrégat ; il référence son `Id`.
4. **Une transaction modifie un seul agrégat** ; les effets sur les autres passent par des événements de domaine.
5. **Value objects immuables** pour tout concept avec des règles (montant, IBAN, SIREN, score de confiance, identifiant d'UO) plutôt que des `str` ou `float` nus.
6. **Pas de logique métier dans les adaptateurs ni dans les routes** : ils traduisent et délèguent.
7. **Ce qui varie par client ou BU vient de la configuration effective** passée au cas d'usage (seuils, plafonds, circuits), jamais d'une constante.

## Créer un nouveau connecteur (exemple fréquent)
1. Vérifie que le port existe dans le contexte concerné ; sinon, définis-le en langage métier.
2. Écris l'adaptateur dans `infrastructure/<systeme>/` : client, mapping vers le modèle canonique, déclaration des capacités.
3. Fais passer la suite de contrat du port (en conteneur si le système est disponible, avec réponses enregistrées sinon).
4. Enregistre-le dans le registre de `bootstrap/` sous un nom utilisable dans le pack (`erp: { type: erpnext }`).
5. Ajoute le type au JSON Schema du pack.

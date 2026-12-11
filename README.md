# Intendant

> *Des agents IA qui servent votre organisation, dans le cadre que vous fixez, et vous rendent des comptes.*

Infrastructure d'agents IA qui s'adapte à chaque organisation.

Dépôt et distribution : `intendant` ; paquet Python et commande : `intendant`.

Socle commun et 6 produits métier (Documents, Données, Connaissances et demandes, Gouvernance, puis Commercial et Espace de travail), déclinés chez chaque client et dans chaque BU par **configuration héritée**, sans modifier le cœur du code. Le dossier de cadrage complet est dans [`cadrage/`](cadrage/README.md).

## État d'avancement

| Bloc | Story | État |
|---|---|---|
| 1a Fondations | S0 Dépôt, outillage qualité, ADR | ✅ |
| 1a Fondations | S1 Configuration effective d'une UO | ✅ |
| 1a Fondations | S2 Schéma du pack et références de secrets | ✅ |
| 1a Fondations | S3 Import de l'annuaire (SCIM 2.0) | ✅ |
| 1a Fondations | S4 Journal d'audit chaîné et traces OpenTelemetry | ✅ |
| 1a Fondations | S5 Passerelle LLM : routage, coût et budget par UO | ✅ |
| 1a Fondations | S6 Traitement en étapes avec pause humaine et reprise (LangGraph) | ✅ |
| 1a Fondations | S7 Démonstration `docker compose` et API FastAPI (santé, OpenAPI) | ✅ |
| 1a Fondations | S8 Interface Angular : connexion OIDC + PKCE, configuration effective d'une UO | ✅ |
| 1b Données de démo | S9 Générateur déterministe : organisation, annuaire, référentiels | ✅ |
| 1b Données de démo | S10 Factures, avoirs et commandes FR / DE, PDF et formats électroniques, vérité terrain | ✅ |
| 1b Données de démo | S11 Catalogue de défauts volontaires paramétrable | ✅ |
| 1b Données de démo | S12 Odoo et ERPNext en conteneurs, transactions injectées | ✅ |
| 1c Produit A — factures | S13 Type de document déclaré dans le pack : champs, contrôles, seuils, action, circuit | ✅ |

## Démarrer

Avec Docker, toute la démonstration en une commande ([ADR-0009](docs/adr/0009-api-et-demonstration-compose.md), [ADR-0010](docs/adr/0010-oidc-keycloak-et-interface-angular.md)) :

```bash
docker compose up
```

```bash
docker compose run --rm --no-deps secrets cat /secrets/connexion.txt
```

L'interface répond sur http://localhost:4200 : connexion par Keycloak (flux OIDC avec PKCE), puis la configuration effective de vos UO, avec l'origine de chaque valeur et les valeurs verrouillées. La seconde commande affiche les comptes de démonstration (alice.martin, bruno.petit, clara.weber, invite) et leur mot de passe, généré au premier lancement. Chaque compte ne voit que ses UO, d'après l'annuaire importé : bruno.petit la France, clara.weber l'Allemagne, invite rien.

Le compte local `admin@intendant.test` ouvre la configuration des deux entités et de leurs BU. Son mot de passe est généré dans le volume de démonstration. La console d'administration de Keycloak utilise son propre compte.

```bash
docker compose exec -T keycloak /bin/bash -c '. /run/demo/intendant-admin.env && printf "%s\n" "$INTENDANT_LOCAL_ADMIN_PASSWORD"'
```

L'API répond aussi sur http://localhost:8000 (`/health`, `/docs`) ; ses routes `/v1` exigent un jeton. Son contrat est versionné dans [`docs/api/openapi.json`](docs/api/openapi.json) et le client TypeScript en est généré (`make api-client`). Pour ajouter Langfuse, qui reçoit les traces de l'API (même commande pour son compte) :

```bash
docker compose --profile langfuse up
```

`docker compose --profile langfuse down -v` efface tout, secrets compris. Tout est publié sur l'hôte local uniquement.

Groupe fictif complet et reproductible (1 500 salariés, fournisseurs FR / DE, référentiels, vérité terrain), voir [ADR-0011](docs/adr/0011-generateur-de-donnees-de-demonstration.md). Il comprend environ 600 documents d'achat (commandes, factures, avoirs en PDF français et allemands ; Factur-X, CII, UBL et XRechnung), la position de chaque champ (`verite-terrain/documents.jsonl`) et le jeu d'évaluation du produit A (`evaluation/produit-a.jsonl`), voir [ADR-0012](docs/adr/0012-documents-d-achat-et-factures-electroniques.md). Environ 38 % des documents reçus portent un défaut volontaire annoté avec le comportement attendu (scans de travers et tamponnés, lots de factures, doublons, erreurs de totaux, changement d'IBAN, instructions cachées, fournisseur inconnu, mélange de langues) ; les instructions cachées forment la suite d'injection `evaluation/injection-produit-a.jsonl`, voir [ADR-0013](docs/adr/0013-defauts-volontaires-des-documents-de-demonstration.md) :

```bash
uv run intendant demo generate --seed 42 --profile eti-standard --out demo
uv run intendant demo generate --out demo-propre --sans-defauts            # jeu sans défaut
uv run intendant demo generate --out demo-scans --defauts defauts.json     # ex. {"scan": 30}
uv run intendant directory import packs/exemple-groupe --scim demo/annuaire
make einvoices   # validation KoSIT (EN 16931, XRechnung) des factures électroniques, docker requis
```

Deux vrais ERP peuplés avec ce groupe, voir [ADR-0014](docs/adr/0014-erp-de-demonstration-et-injection.md) : Odoo 19 pour Exemple France (ses BU en comptes analytiques) sur http://localhost:8069, ERPNext v16 pour Exemple Deutschland sur http://localhost:8090. Environ 8 Go d'images. `demo inject` crée fournisseurs (avec adresse et IBAN), produits, UO, commandes confirmées et réceptions, partielles comprises ; les factures n'y sont pas, c'est le produit A qui en crée les brouillons. L'injection se rejoue sans rien recréer et reprend là où une interruption l'a arrêtée :

```bash
docker compose --profile erp up -d --wait odoo erpnext-frontend erpnext-worker
docker compose run --rm --no-deps secrets cat /secrets/erp-connexion.txt   # comptes administrateur
for f in odoo-injection erpnext-injection; do docker compose run --rm --no-deps -T secrets cat /secrets/$f.env > $f.env; done
set -a; . ./odoo-injection.env; . ./erpnext-injection.env; set +a
uv run intendant demo inject --from demo
```

Chaque ERP a deux comptes techniques à clé d'API : `intendant-injection`, et `intendant-produit-a`, limité à la lecture et aux brouillons de facture (jamais de validation). Le workflow `Démo ERP` refait tout chaque nuit et échoue au-delà de 15 minutes.

Sans Docker, avec la CLI :

```bash
uv sync
uv run intendant pack validate packs/exemple-groupe
uv run intendant pack resolve packs/exemple-groupe --ou exemple-deutschland/bu-equipements
uv run intendant documents types packs/exemple-groupe --ou exemple-france/bu-services
uv run intendant documents check packs/exemple-groupe note.json --type note_de_frais --ou exemple-france/bu-services
uv run intendant directory import packs/exemple-groupe --scim packs/exemple-groupe/annuaire-demo
uv run intendant audit verify packs/exemple-groupe
echo "Facture 118" | INTENDANT_LLM_SIMULATION=1 uv run intendant llm complete packs/exemple-groupe \
  --uo exemple-deutschland/bu-equipements --produit documents --tache extraction \
  --instructions "Extrais le montant." --sensible
uv run intendant llm spend packs/exemple-groupe
uv run intendant workflow start packs/exemple-groupe approbation_depense \
  --uo exemple-deutschland/bu-equipements --entree reference=R-42 --entree montant=3000
uv run intendant workflow decide packs/exemple-groupe <identifiant> --uo exemple-deutschland --decision approuve
uv run intendant serve   # API sur http://127.0.0.1:8000
```

`resolve` affiche chaque paramètre effectif et le fichier qui l'a fixé ; avec `--secrets`, il résout les références de secrets (`env://`, `vault://`) et les affiche masquées. `validate` refuse (code de sortie 1) un pack qui ne respecte pas son JSON Schema, contient une référence de secret mal formée, ou dont une BU assouplit une règle de sécurité du groupe ou modifie une valeur verrouillée. `directory import` lit un export d'annuaire SCIM 2.0 : les UO et les utilisateurs suivent alors la structure réelle du client, et une surcharge qui vise une UO absente de l'annuaire rend le pack invalide.

Les types de document du produit A (facture, avoir, bon de commande, et ceux qu'ajoute le client) se déclarent dans le pack, sous `products.documents.types` : champs en JSON Schema, contrôles du catalogue, seuil de confiance, plafond, action et circuit de validation par paliers de montant ([ADR-0015](docs/adr/0015-types-de-document-declares-dans-le-pack.md), [modèles canoniques](docs/modeles-canoniques.md)). `documents types` affiche les types effectifs d'une UO et l'origine de chaque valeur ; `documents check` vérifie un document JSON contre son type. `pack validate` refuse une UO qui abaisse un seuil, relève un plafond, retire un contrôle ou une revue humaine obligatoire, et tout type, groupe compris, qui laisserait passer un changement d'IBAN sans humain.

Chaque UO déclare ses sources de documents dans le pack, sous `products.documents.sources` : un dossier surveillé ou une boîte IMAP, dont le mot de passe est une référence de secret ([ADR-0016](docs/adr/0016-ingestion-des-documents.md)). `documents ingest <pack> --ou <UO>` relève une fois chaque source : un document est reconnu à son contenu (PDF, XML, PNG, JPEG, TIFF), borné en taille et en pages, admis une seule fois par UO (empreinte SHA-256), dans la limite d'un quota horaire par source et par UO, au-delà duquel il attend dans sa source. Chaque document admis est stocké sous le préfixe de son UO et démarre un traitement `document_recu`. Une facture électronique (Factur-X, CII, UBL, XRechnung) y est lue sans LLM et passe en attente de contrôles ; une Factur-X dont le PDF visible diffère du XML impose une revue humaine ; les autres documents sont orientés vers l'extraction ([ADR-0017](docs/adr/0017-lecture-des-factures-electroniques.md)). Sans Redis ni S3, tout reste dans le pack (`.intendant/`) ; avec `INTENDANT_REDIS_URL` et `INTENDANT_S3_*`, la file Arq est traitée par `documents worker`. Démonstration :

```bash
docker compose --profile documents up -d
```

```bash
docker compose cp facture.pdf documents-worker:/app/packs/exemple-groupe/depot/exemple-france/bu-services/
```

```bash
docker compose exec documents-worker sh -c '. /run/demo/documents.env && intendant documents ingest packs/exemple-groupe --ou exemple-france/bu-services'
```

Pour explorer les étapes dans **Pièces reçues** et la file **Validations**, chargez le parcours de démonstration. La relève, le stockage, l'OCR, les preuves, les contrôles et les décisions s'exécutent normalement. Les réponses d'extraction sont rejouées sur les pièces fictives, sans clé de modèle.

```bash
docker compose --profile documents cp scripts/charger_demo_documents.py documents-worker:/tmp/charger_demo_documents.py
docker compose --profile documents exec documents-worker sh -c '. /run/demo/documents.env && python /tmp/charger_demo_documents.py /app/packs/exemple-groupe'
```

| Pièce | Cas à explorer |
|---|---|
| `DEMO-AUTO` | Un dépôt approuvé automatiquement et un second PDF avec la même référence signalé comme doublon |
| `DEMO-CONFIANCE` | Un total de faible confiance surligné dans la fiche de validation |
| `DEMO-ECART` et `DEMO-IBAN` | Un écart de totaux et un changement d'IBAN sur une facture UBL |
| `DEMO-LOT-A` et `DEMO-LOT-B` | Deux plages du même PDF, chacune avec sa décision |
| Lot à revoir | Deux factures sur la même page, avec des limites ambiguës |
| `DEMO-SCAN` et `DEMO-MEMOIRE` | Un PDF scanné et une Factur-X complétée avec consultation de la mémoire fournisseur |
| `DEMO-PLAFOND` | Un montant qui dépasse le plafond de la BU allemande |

Pour un PDF texte à pièce unique, la relève classe la pièce puis extrait les champs selon le schéma effectif de l'UO. Le traitement conserve une confiance et une position sur la page d'origine par champ, ainsi que le coût LLM cumulé. Il atteint `attente_controles` une fois les preuves et les champs validés. Une pièce bloquée reste en `attente_extraction` avec un motif. Les scans, les lots et le complément des Factur-X incomplètes relèvent de la tranche suivante. [ADR-0019](docs/adr/0019-extraction-des-pdf-texte.md)

Les deux appels exigent un modèle autorisé par `llm.sensitive_tasks` dans le pack et un budget disponible. Le pack de démonstration déclare cette route pour l'entité allemande, avec un fournisseur compatible OpenAI à configurer via `INTENDANT_LLM_LOCAL_DE_URL` dans l'environnement du worker ou de la CLI. Les tests de démonstration rejouent les réponses avec la passerelle et le pack réels.

Les actions sensibles (import de l'annuaire, consultation d'un membre, résolution des secrets) sont inscrites dans un journal d'audit chaîné par hash, `<pack>/.intendant/audit.jsonl`, hors Git. `audit verify` détecte toute modification, suppression ou insertion ; notez la tête qu'il affiche hors du journal et repassez-la avec `--ancre` pour détecter aussi une troncature ([ADR-0006](docs/adr/0006-journal-d-audit-chaine.md)). L'acteur vient de `INTENDANT_ACTOR` (par exemple `oidc:<sujet>`), sinon du compte système (`local:<compte>`). Les traitements sont tracés en OpenTelemetry avec `intendant.uo` et `intendant.product` : définissez `OTEL_EXPORTER_OTLP_ENDPOINT` (par exemple `http://localhost:4318`) pour les exporter en OTLP.

Tout appel à un modèle passe par la passerelle `intendant llm` ([ADR-0007](docs/adr/0007-passerelle-llm.md)) : le modèle vient de la configuration de l'UO, une tâche `--sensible` part vers le modèle imposé par `llm.sensitive_tasks` (ou est refusée), et le coût est réservé avant l'envoi sur le budget mensuel de l'UO et de ses ancêtres (code de sortie 1 en cas de refus). Les dépenses sont dans `<pack>/.intendant/couts-AAAA-MM.jsonl`, hors Git. Sans `INTENDANT_LLM_SIMULATION=1`, les modèles Anthropic utilisent `ANTHROPIC_API_KEY` (ou un profil `ant auth login`), et le modèle allemand `INTENDANT_LLM_LOCAL_DE_URL`.

Les traitements en étapes sont des graphes LangGraph ([ADR-0008](docs/adr/0008-orchestration-workflowrunner.md)) : `workflow start` lance un traitement jusqu'à sa fin ou sa pause pour validation humaine, `workflow decide` le reprend, même après un redémarrage, si la décision vient de l'UO du traitement ou d'un de ses ancêtres. L'état est persisté dans Postgres si `INTENDANT_DATABASE_URL` est défini (base en UTF8), sinon dans `<pack>/.intendant/traitements.sqlite`. Chaque étape est tracée et auditée avec l'UO.

## Qualité

```bash
make check   # ruff, mypy --strict, contrats d'architecture, tests et couverture, pip-audit
```

Les règles de développement (DoR, BDD, TDD, architecture hexagonale, contrôles) sont décrites dans les skills du dépôt, sous [`.claude/skills/`](.claude/skills/).

## Architecture

Monolithe modulaire, hexagonal par contexte métier ([ADR-0001](docs/adr/0001-monolithe-modulaire-hexagonal.md)) ; orchestration LangGraph cantonnée à l'infrastructure ([ADR-0002](docs/adr/0002-langgraph-pour-l-orchestration.md)) ; règles de fusion de la configuration déclarées ([ADR-0003](docs/adr/0003-politique-de-fusion-declarative.md)) ; secrets passés par référence ([ADR-0004](docs/adr/0004-secrets-par-reference.md)) ; annuaire importé en instantané local ([ADR-0005](docs/adr/0005-annuaire-importe-en-instantane.md)) ; journal d'audit chaîné et traces OpenTelemetry derrière des ports ([ADR-0006](docs/adr/0006-journal-d-audit-chaine.md)) ; passerelle LLM avec réservation du coût ([ADR-0007](docs/adr/0007-passerelle-llm.md)) ; traitements en étapes avec pause humaine ([ADR-0008](docs/adr/0008-orchestration-workflowrunner.md)) ; API FastAPI et démonstration `docker compose` ([ADR-0009](docs/adr/0009-api-et-demonstration-compose.md)) ; authentification OIDC, périmètre de lecture et interface Angular ([ADR-0010](docs/adr/0010-oidc-keycloak-et-interface-angular.md)) ; générateur de données de démonstration déterministe ([ADR-0011](docs/adr/0011-generateur-de-donnees-de-demonstration.md)) ; documents d'achat positionnés et factures électroniques validées par KoSIT ([ADR-0012](docs/adr/0012-documents-d-achat-et-factures-electroniques.md)) ; types de document déclarés dans le pack ([ADR-0015](docs/adr/0015-types-de-document-declares-dans-le-pack.md)) ; ingestion des documents par sources du pack, stockage objet et file Arq ([ADR-0016](docs/adr/0016-ingestion-des-documents.md)) ; lecture sans LLM des factures électroniques ([ADR-0017](docs/adr/0017-lecture-des-factures-electroniques.md)) ; nom du projet ([ADR-0018](docs/adr/0018-renommage-en-intendant.md)).

```
src/intendant/
├── shared_kernel/   bootstrap/
├── socle/           # audit, llm (passerelle), orchestration (LangGraph), sante, observabilite
├── organisation/    # UO, configuration hiérarchique (domain, application, infrastructure, entrypoints)
└── documents/       # produit A : types de document, contrôles, validation
packs/exemple-groupe/  # pack de démonstration : 3 BU, 2 pays
tests/                 # unit, contract, bdd (Gherkin en français), architecture
```

## Licence
Apache 2.0.

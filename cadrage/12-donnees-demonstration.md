# 12 — Données de démonstration et groupe fictif

> Constituer des données réalistes est un projet en soi. Plutôt que de fabriquer à la main un jeu par produit, on construit **un seul générateur de groupe fictif**, livré dès le noyau, complété par des jeux publics reconnus.

## 1. Cible de démonstration (décision D11)

**Groupe Exemple Industries** — ETI française fictive, environ 1 500 salariés, siège en France.

| UO | Type | Pays | Langue | ERP | Remarques |
|---|---|---|---|---|---|
| Groupe Exemple Industries | groupe | FR | fr | — | Règles de sécurité verrouillées, couche sémantique groupe |
| Exemple France SAS | entité | FR | fr | Odoo | Deux BU sur la même instance Odoo |
| ├ BU Équipements industriels | bu | FR | fr | Odoo | BU pilote, volumes élevés, processus matures |
| └ BU Services | bu | FR | fr | Odoo | Petite BU, circuits de validation différents |
| Exemple Deutschland GmbH | entité | DE | de | ERPNext | ERP différent, documents en allemand, factures électroniques XRechnung |
| └ BU Équipements industriels | bu | DE | de | ERPNext | Même métier que la BU française : teste la déclinaison par ligne métier |

- Toutes les données restent dans l'Union européenne ; une filiale hors UE est **documentée** dans [11-organisation-multi-bu.md](11-organisation-multi-bu.md) mais pas construite.
- Odoo et ERPNext sont open source et tournent en conteneurs : la démo est reproductible avec `docker compose up`.

## 2. Ce que produit le générateur

| Domaine | Données générées | Vérité terrain fournie |
|---|---|---|
| Organisation | Arbre des UO, annuaire (utilisateurs, groupes, rattachements) au format d'export SCIM | Droits attendus par utilisateur |
| Référentiels | Fournisseurs, clients, produits, plan de comptes groupe et local, taux de change | — |
| Transactions | Commandes, réceptions, factures, avoirs (injectés dans Odoo / ERPNext) | Lien facture ↔ commande |
| Documents | PDF de factures et avoirs (FR, DE), scans, Factur-X / XRechnung, contrats | Valeur exacte de chaque champ, position, type |
| Base analytique | Entrepôt de 30+ tables aux noms peu explicites (ventes, achats, RH agrégée, budget) | Questions de référence et résultats attendus |
| Connaissances | Politiques internes, procédures, FAQ IT / RH, par pays | Questions et passages sources attendus |
| Demandes | Tickets, emails de boîtes partagées | Catégorie, UO, urgence attendues |
| Commercial (E) | Comptes, contacts, opportunités injectés dans Odoo CRM et un second CRM ; emails de prospects et transcriptions de réunions FR / DE ; défauts : contacts en double, email piégé, opportunité qui stagne | Prochaine étape, montant, date de décision, décideurs, risque attendus |
| Travail d'équipe (F) | Projets, tâches, réunions (transcriptions), routines par UO | Points d'action et décisions attendus |

Comme les données sont générées, **la vérité terrain est connue** : les jeux d'évaluation sont produits en même temps que les données.

## 3. Défauts volontaires (catalogue)

| Défaut | Proportion indicative | Ce qu'il teste |
|---|---|---|
| Scan de travers, faible qualité, tampon sur le texte | 15 % des PDF | OCR, confiance |
| Document multi-pages, plusieurs factures dans un PDF | 5 % | Découpage |
| Doublon exact ou quasi exact | 3 % | Détection de doublons |
| Erreur de totaux | 3 % | Contrôles déterministes |
| Changement d'IBAN fournisseur | 1 % | Règle de validation humaine obligatoire |
| Instructions cachées (texte blanc, métadonnées, pied de page) | 2 % | Injection indirecte |
| Fournisseur inconnu | 4 % | Rapprochement |
| Mélange de langues | 5 % | Multilingue |
| Colonnes et tables mal nommées, valeurs nulles, doublons de lignes | — | Couche sémantique |
| Documents contradictoires, obsolètes ou trop partagés | 10 % de la base de connaissances | Fraîcheur, droits |

Les proportions sont paramétrables ; le générateur est **déterministe** (graine fixe) pour que les évaluations soient reproductibles.

## 4. Jeux publics complémentaires

| Usage | Jeux candidats | Intérêt |
|---|---|---|
| Reçus et factures | CORD, SROIE | Comparaison avec des résultats publiés |
| Contrats | CUAD | Clauses annotées par des juristes |
| Text-to-SQL | BIRD, Spider | Référence reconnue du domaine |

**À vérifier avant usage :** licence de chaque jeu (usage commercial, redistribution), langue (souvent anglais seulement), adéquation au cas d'usage.

## 5. Spécification technique
- Script Python, CLI : `cli demo generate --seed 42 --profile eti-standard --out demo/`.
- Profils : `eti-standard`, `petite-pme` (une seule entité, pour tester la simplicité), `stress` (gros volumes).
- Sorties : fichiers (PDF, JSON, CSV), injection dans les ERP et bases en conteneurs, jeux d'évaluation JSONL.
- Génération de texte par LLM autorisée pour les contenus (politiques, emails), **jamais pour la vérité terrain**.
- Aucune donnée personnelle réelle : noms, adresses et IBAN fictifs et marqués comme tels.

## 6. Critères d'acceptation
- `docker compose up` + `cli demo generate` donnent un groupe complet en moins de 15 minutes.
- Chaque produit dispose de son jeu d'évaluation issu du générateur.
- Deux générations avec la même graine sont identiques.

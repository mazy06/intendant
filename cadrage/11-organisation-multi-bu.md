# 11 — Organisations multi-BU et multi-pays

> Cible : un groupe composé de business units (BU) hétérogènes, réparties dans plusieurs pays, avec leurs propres outils, langues, réglementations et niveaux de maturité. Le groupe veut **de la cohérence** (sécurité, gouvernance, consolidation) ; chaque BU veut **de l'autonomie** (ses processus, ses outils, son rythme).
>
> **Ce qui est construit vs documenté.** La démonstration cible une ETI française de 3 BU dont une en Allemagne (voir [12-donnees-demonstration.md](12-donnees-demonstration.md)), toutes dans l'UE. Les cas plus larges de ce document (filiales hors UE, topologie fédérée, réglementations hors UE) sont **conçus et documentés, pas construits** : un schéma argumenté suffit à le démontrer.

## 1. Ce qui varie d'une BU à l'autre

| Dimension | Exemples |
|---|---|
| Systèmes | BU France sur Odoo, BU Allemagne sur SAP on-prem, BU États-Unis sur NetSuite ; Zendesk ici, ServiceNow là |
| Langue et formats | Français, allemand, anglais ; formats de date, de nombre, devises |
| Réglementation | RGPD, loi suisse nLPD, UK GDPR, lois américaines par État, PIPL en Chine, LGPD au Brésil |
| Fiscalité et documents | Formats de facture électronique propres à chaque pays, règles de TVA |
| Résidence des données | Obligation ou préférence de garder les données dans le pays ou la région |
| Processus | Circuits de validation, seuils, organisation du support |
| Maturité | BU pilote enthousiaste, BU réticente, BU sans équipe IT |
| Budget | Coûts supportés par la BU ou refacturés par le groupe |

## 2. Modèle : arbre d'unités organisationnelles

Le niveau « tenant = un client » reste valable. À l'intérieur, l'organisation est un **arbre d'unités organisationnelles (UO)** dont les types sont définis par le client, pas codés en dur.

```
Groupe Exemple Industries                (type: groupe)        résidence: UE
├── Exemple France SAS                   (type: entite)        pays: FR   ERP: Odoo
│   ├── BU Équipements industriels       (type: bu)
│   └── BU Services                      (type: bu)
└── Exemple Deutschland GmbH             (type: entite)        pays: DE   ERP: ERPNext
    └── BU Équipements industriels       (type: bu)

Extension documentée seulement :
└── Exemple Inc.                         (type: entite)        pays: US   résidence: US
```

- Une BU présente dans plusieurs pays apparaît dans chaque entité : on peut l'adresser **par ligne métier** (toutes les « BU Équipements ») ou **par géographie** (tout « Europe »). C'est une organisation matricielle.
- Chaque UO porte des attributs : pays, langue, fuseau horaire, devise, région de résidence, niveau de confidentialité par défaut, centre de coût.
- L'arbre et les rattachements des utilisateurs sont **importés de l'annuaire** (Entra ID, Google Workspace, SIRH) : le pack ne contient que le mapping annuaire → UO et les surcharges de configuration. Voir [01-socle-commun.md](01-socle-commun.md), section 3.2.

## 3. Héritage de configuration

### 3.1 Principe
```
pack groupe (base)  →  surcharge région (si utilisée)  →  surcharge entité  →  surcharge BU  →  surcharge site
```
Chaque niveau ne contient **que ce qui diffère**. La configuration effective d'une UO est la fusion de tous ses ancêtres.

### 3.2 Règles de fusion
| Type de paramètre | Règle |
|---|---|
| Valeurs simples (langue, seuil, modèle) | Le niveau le plus bas l'emporte, sauf si verrouillé |
| Listes (sources, catégories) | Ajout par défaut ; remplacement explicite avec `replace: true` |
| **Sécurité et conformité** | **Le plus restrictif l'emporte** : une BU peut durcir une règle du groupe, jamais l'assouplir |
| Paramètres verrouillés (`locked: true`) | Non modifiables par les niveaux inférieurs |
| Budgets | Le budget d'une UO enfant ne peut pas dépasser celui de son parent |

### 3.3 Exemple
```yaml
# packs/exemple-groupe/pack.yaml  (niveau groupe)
directory: directory.yaml          # mapping annuaire → UO
defaults:
  llm: { default: claude-sonnet-5-5 }
  security:
    pii_masking: [iban, email, telephone]      # locked
    locked: [pii_masking, audit]
  products:
    documents: { auto_validate_threshold: 0.95, max_auto_amount: 5000 }

# packs/exemple-groupe/overlays/exemple-deutschland.yaml  (niveau entité)
locale: { language: de, currency: EUR }
llm:
  sensitive_tasks: local/modele-heberge-en-allemagne
connectors:
  erp: { type: erpnext, endpoint: ${ERPNEXT_DE_URL} }
products:
  documents:
    einvoice_formats: [xrechnung, zugferd]
    max_auto_amount: 2000                      # plus restrictif : autorisé

# packs/exemple-groupe/overlays/exemple-france/bu-services.yaml  (niveau BU)
products:
  documents:
    approval_chain: [manager_bu, daf_france]  # circuit propre à cette BU
```

### 3.4 Outillage
- `cli pack resolve --ou "Exemple Deutschland GmbH/BU Équipements industriels"` : affiche la configuration effective et **l'origine de chaque valeur**.
- `cli pack diff --ou A --ou B` : compare deux BU (extension).
- La CI refuse toute surcharge qui assouplit une règle de sécurité ou modifie une valeur verrouillée.

## 4. Systèmes hétérogènes et modèle canonique

- Chaque BU déclare ses propres connecteurs ; un même produit fonctionne avec ERPNext en Allemagne et Odoo en France.
- Chaque objet métier a un **modèle canonique** (facture, fournisseur, commande, ticket, contrat, indicateur). Chaque connecteur fait le mapping entre le format de la BU et le modèle canonique.
- Bénéfices : consolidation groupe possible, évaluations comparables entre BU, réutilisation des prompts.
- Les référentiels partagés (fournisseurs groupe, plan de comptes groupe, catalogue produits) sont des connecteurs à part, consultés en lecture.

## 5. Droits et cloisonnement

- **Cloisonné par défaut** : un utilisateur n'accède qu'aux données de ses UO.
- Les rôles sont **portés par une UO** : « manager » sur « BU Services / France » ne donne rien sur « BU Services / États-Unis ».
- Rôles transverses explicites : contrôleur de gestion groupe (lecture consolidée), responsable ligne métier (toutes les BU d'un métier).
- **Administration déléguée** : chaque BU a ses administrateurs pour ses surcharges, dans les limites fixées par le groupe.
- Partage entre BU **sur autorisation explicite** (ex. la BU France partage sa bibliothèque de réponses aux appels d'offres avec la BU Belgique), tracé dans l'audit.
- Le filtrage s'applique **à la recherche** (index, requêtes SQL), pas seulement à l'affichage.

## 6. Résidence des données et topologies de déploiement

| Topologie | Quand | Description |
|---|---|---|
| **Centralisée** (cas de la démonstration) | Toutes les BU dans une même zone réglementaire | Une instance pour tout le groupe |
| **Fédérée régionale** (recommandée pour les groupes internationaux ; **documentée, non construite**) | Plusieurs zones avec exigences de résidence | Un **plan de contrôle** central (configuration, gouvernance, métriques agrégées sans données personnelles) et des **plans de données** régionaux (stockage, index, traitements, modèles) |
| **Locale** | Pays à exigence forte (localisation obligatoire, secteur sensible) | Instance dans le pays, éventuellement isolée, synchronisant seulement sa configuration |

Règles :
- Les données d'une UO ne sortent pas de sa région de résidence, **y compris vers le LLM** : le routage choisit un modèle hébergé dans la région autorisée ou un modèle local.
- Les consolidations groupe ne remontent que des **agrégats** sans données personnelles, sauf base légale documentée.
- Chaque transfert hors région est déclaré dans la matrice de flux.

## 7. Réglementations locales (à valider avec les juristes du client)

| Zone | Points d'attention |
|---|---|
| Union européenne | RGPD, AI Act, réglementations sectorielles (DORA pour la finance, NIS2) |
| Royaume-Uni | UK GDPR, mécanismes de transfert propres |
| Suisse | nLPD |
| États-Unis | Lois de protection des données par État, règles sectorielles (santé, finance), lois locales sur les décisions automatisées |
| Chine | PIPL, localisation des données, restrictions sur les modèles utilisables |
| Brésil, Inde | LGPD, DPDP |

Facturation électronique : formats et calendriers obligatoires propres à chaque pays (par exemple Factur-X en France, XRechnung en Allemagne, FatturaPA en Italie). Le produit A. Documents les lit nativement par pays, sans LLM.

Le pack de chaque UO référence un **profil réglementaire** qui active automatiquement les contrôles correspondants (durées de conservation, masquage, résidence, mentions de transparence).

## 8. Langues, fuseaux et formats
- Interface, prompts et réponses dans la langue de l'utilisateur ; sources en n'importe quelle langue (recherche multilingue).
- Horaires d'escalade et délais calculés selon le fuseau et les jours fériés de l'UO.
- Montants dans la devise locale, avec conversion au taux du groupe pour les consolidations (taux fournis par un connecteur).

## 9. Coûts et refacturation
- Coûts LLM et infrastructure attribués par UO et par produit.
- Budgets hiérarchiques ; alertes au responsable de chaque UO.
- Export de refacturation mensuel (format CSV ou connecteur vers l'outil de contrôle de gestion).

## 10. Gouvernance groupe et BU

| Instance | Rôle |
|---|---|
| **Centre d'excellence IA du groupe** | Socle, sécurité, catalogue de produits, règles verrouillées, choix des modèles autorisés |
| **Référent IA par BU** | Priorités locales, configuration, adoption, retours |
| **Comité d'activation** | Valide l'activation d'un produit dans une BU (évaluations passées, AIPD si nécessaire) |

- **Catalogue de produits** : chaque produit a une fiche, un statut par BU (disponible, en pilote, actif, suspendu) et ses résultats d'évaluation.
- **Promotion des bonnes pratiques** : une surcharge de BU efficace (prompt, règle, jeu de référence) peut être promue en modèle groupe.
- **Comparaison entre BU** : mêmes indicateurs pour toutes les BU, ce qui permet d'identifier les meilleures pratiques et les BU à accompagner.

## 11. Déploiement par vagues

| Vague | Cible | Objectif |
|---|---|---|
| 1 | Une BU pilote motivée, dans le pays du siège | Prouver la valeur, construire le modèle canonique |
| 2 | BU du même métier dans d'autres pays | Prouver la déclinaison : nouveaux connecteurs, langues, réglementation |
| 3 | BU d'autres métiers | Prouver l'extensibilité |
| 4 | Généralisation | Administration déléguée, BU autonomes |

À chaque vague, mesurer le **temps d'activation d'une nouvelle BU** : c'est l'indicateur clé de la déclinabilité.

## 12. Critères d'acceptation (démonstration portfolio)
- Le groupe fictif de la démonstration : **3 BU dans 2 pays** (deux BU en France sur Odoo, une BU en Allemagne sur ERPNext, en allemand), arbre et utilisateurs importés depuis un export d'annuaire.
- Un schéma d'architecture argumenté de la topologie fédérée (UE / États-Unis), sans implémentation.
- Le même produit tourne dans les 3 BU **sans modification de code** ; la BU française et la BU allemande du même métier sont comparables.
- Un utilisateur d'une BU ne voit jamais les données d'une autre ; le contrôleur groupe voit les agrégats consolidés.
- Une surcharge qui assouplit une règle de sécurité est rejetée en CI.
- Ajout d'une 4e BU chronométré : objectif moins de 2 jours.

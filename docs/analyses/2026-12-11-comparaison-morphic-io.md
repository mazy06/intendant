# Comparaison avec Morphic (morphic.io) et changement de nom

> Date : 2026-12-11. Source : 10 pages publiques de morphic.io/fr (accueil, Morphic Core, Revenue Agent, Workspace, tarifs, IA souveraine, société, partenaires, place de marché, confidentialité). Ce sont des affirmations marketing, non vérifiées.

## 1. Verdict

**Même catégorie, produit différent, nom identique.**

- **Catégorie commune** : plateforme d'agents IA pour l'entreprise. Les deux projets mettent en avant les mêmes principes : souveraineté des données, indépendance du modèle, humain dans la boucle, permissions par action et façade MCP.
- **Marché différent** :
  - Morphic.io est un SaaS horizontal, tourné vers le commercial (Revenue Agent : CRM, relances, pipeline) et le travail d'équipe (Workspace : tâches, réunions, routines). Il est vendu en libre-service, au crédit, avec plus de 60 intégrations grand public.
  - Notre projet vise le back-office des groupes multi-BU : comptabilité fournisseurs, données, connaissances, gouvernance. Il se déploie chez le client par un FDE (Forward Deployed Engineer), configuré par pack et branché sur l'ERP, avec audit chaîné et évaluations avant mise en production.
- **Conséquence immédiate** : le nom « Morphic » est déjà pris par un acteur du même secteur, qui revendique la même promesse d'« IA souveraine ». Ce conflit entraîne un risque de marque, une confusion pour les prospects et un référencement impossible. **Il faut renommer avant toute démo publique** (S25-S27, démo en ligne et articles).

## 2. Ce que Morphic.io propose et que nous n'avons pas

| Capacité chez Morphic.io | Chez nous | Recommandation |
|---|---|---|
| **Moteur de contexte / ontologie** : graphe d'entités (personnes, sociétés, transactions, documents) ; chaque champ renvoie à sa source et hérite des permissions de la source | Modèles canoniques par produit (`shared_kernel`) ; position par champ prévue en S16 ; droits à la recherche prévus en C1 | **Adapter.** Déjà aligné sur notre principe « chaque réponse est sourcée ». Introduire un **référentiel d'entités partagé** (fournisseur, client, commande, salarié) seulement quand C1 ou B en a besoin (règle de trois), avec origine et droits par valeur |
| **« Savoir tribal »** : décisions et parcours capturés pendant l'exécution, puis réutilisés | Corrections humaines réinjectées dans le jeu d'évaluation (fiche A) | **Améliorer, priorité haute.** En S18 (validation), enregistrer chaque correction comme exemple structuré. Une **mémoire par fournisseur** (mise en page, champs souvent corrigés, compte de charge habituel) sert ensuite à l'extraction (S16) et aux contrôles (S17). C'est un gain direct sur l'indicateur « documents traités sans correction ≥ 60 % » |
| **Garde-fous par agent, lisibles** : lecture autorisée, écriture soumise à approbation, accès bloqué | Capacités `read`/`write` par connecteur, seuils et circuits par type (S13), écriture explicite | **Rendre visible.** Dans la console (S23), afficher pour chaque produit et chaque UO une matrice « action → autorisé / approbation / bloqué ». Nous avons les règles, pas leur présentation |
| **Serveur MCP** hébergé (jeton Bearer) | S20 prévu, avec les droits de l'utilisateur | **Garder et avancer.** Notre version (droits de l'utilisateur, pas un jeton global) est plus sûre : c'est un argument de vente. Envisager de faire passer S20 avant S19 |
| **Canaux** : agents dans Slack, e-mail, Telegram ; assistant de réunion | Teams/Slack en extension | **Adapter.** Pour le produit A, notifier la file de validation (S18) dans Teams ou Slack. Les valideurs y vivent déjà. L'assistant de réunion est hors de notre cible |
| **Routines planifiées** (point du matin, rapport d'hygiène CRM) | Relève déclenchée par cron (S14) | **Plus tard.** Notion de tâche planifiée dans le socle quand deux produits en auront besoin (relève A, rapport B, resynchronisation C) |
| **Largeur d'intégrations** (60+, Zapier, Make, n8n) | Peu de connecteurs, choisis | **Ne pas copier.** Offrir plutôt une échappatoire peu coûteuse : MCP (S20) et **webhooks sortants** signés (événements « facture validée », « doublon détecté »), utilisables depuis n8n ou Make |
| **Mise en route en 15 min, libre-service** | Déploiement en moins de 10 jours ouvrés par un FDE | **Adapter l'avant-vente.** Ajouter au kit d'avant-vente (R4) un **diagnostic de préparation des données** : on lit un échantillon (dossier ou boîte de factures, export ERP), puis on mesure la part de factures électroniques, le taux de lecture, les doublons et les fournisseurs inconnus. Résultat : un rapport en une heure. Nos briques S14, S15 et S17 le permettent presque |
| **Tarifs publics** au crédit, programme partenaires (20 à 30 % de commission) | SaaS multi-clients exclu ; méthodologie client sans grille de prix | **À décider.** Une offre type (pilote forfaitaire, puis abonnement par produit et par BU, coûts LLM refacturés au réel grâce au coût par UO) dans `09-methodologie-client.md` |

## 3. Ce que nous avons et que Morphic.io ne montre pas

À conserver et à mettre en avant, car ce sont nos différences :

1. **Multi-BU et multi-pays** : configuration héritée, la règle la plus restrictive l'emporte pour la sécurité, valeurs verrouillées, cloisonnement par UO. Morphic.io ne parle pas de groupes.
2. **Preuve** : évaluations avant mise en production, suites d'injection et d'isolation en CI, scores publiés par langue et par UO. Morphic.io n'affiche aucun chiffre vérifiable.
3. **Traçabilité** : journal d'audit chaîné, OpenTelemetry, coût par UO, produit et utilisateur, budgets avec coupure.
4. **Conformité explicite** : RGPD, AI Act, CSE et ANSSI dans le cadrage. Morphic.io ne cite **aucune certification** et ne dit pas si les données servent à l'entraînement.
5. **Métier réel du back-office** : réforme de la facturation électronique de 2026, lecture sans LLM (S15 : 100 % des champs exacts), ERP Odoo et ERPNext, documents en français et en allemand.

**À faire** : transformer le dossier `02-securite-conformite.md` en une page publique de **centre de confiance** (hébergement, sous-traitants, non-entraînement, journalisation, conservation). C'est le manque le plus visible de Morphic.io, et nous l'avons presque.

## 4. Point de vigilance : la souveraineté

Si nous revendiquons la souveraineté (c'est le terrain de Morphic.io et un critère d'achat en France), notre plan de démo actuel la contredit. Il repose sur AWS eu-west-3 et Amazon Bedrock : un fournisseur soumis au Cloud Act, même en région Paris.

Recommandations :

- **Garder AWS pour la démo** (coût, rapidité), mais documenter et tester un **profil d'hébergement souverain** : OVHcloud, Scaleway ou Outscale (SecNumCloud si exigé), Helm identique (S24).
- **Prévoir un modèle souverain derrière la passerelle** : Mistral (API UE ou auto-hébergé), ou un modèle local via l'adaptateur compatible OpenAI. Il est déjà prévu (D17) : le **démontrer** dans un scénario.
- Profil de confidentialité « souverain » dans le pack : seuls les modèles UE ou locaux sont autorisés. La passerelle (S5) route déjà par niveau de confidentialité.

## 5. Ce qu'il ne faut pas faire

- Ne pas devenir un espace de travail horizontal (CRM, réunions, tâches) : nous perdrions notre différence (back-office, groupes, preuve) face à des acteurs mieux financés.
- Ne pas viser 60 connecteurs : le MCP et les webhooks donnent la largeur, nos connecteurs donnent la profondeur (ERP, droits, contrats de test).

## 6. Changement de nom

### Critères
Français mais prononçable à l'étranger (clients allemands) ; évoque la confiance, le service rendu pour le compte de l'entreprise, la trace ; libre dans le logiciel et l'IA (classes 9 et 42) ; court, utilisable comme commande CLI.

### Candidats

| Nom | Sens | Pour | Contre | Recherche rapide (2026-12-11) |
|---|---|---|---|---|
| **Intendant** | Celui qui gère les affaires d'une maison pour le compte de son maître et lui rend des comptes | Exactement notre promesse : des agents qui agissent pour l'entreprise, dans des limites, et rendent compte (audit). Compris en anglais et en allemand (*Intendant*) | Connotation « intendance » un peu administrative | Aucun produit IA de ce nom trouvé |
| **Escouade** | Petite équipe organisée | Image d'une équipe d'agents spécialisés | Connotation militaire ou policière ; difficile pour un germanophone | Rien d'identique ; le plus proche est « Swarm Squad » |
| **Escient** | « À bon escient » : avec discernement | Jugement, humain dans la boucle, sobriété | Mot rare ; homonymes anglo-saxons (électronique grand public, pharmacie) à vérifier | Pas de produit IA d'entreprise trouvé |
| **Greffier** | Tient les registres et authentifie les actes | Documents, preuve, traçabilité | Confusion avec la justice ; trop centré sur le produit A | Non recherché |
| ~~Trame~~ | Fil qui tient le tissu | Image du socle | **Écarté** : Trame Labs, startup française d'IA pour la finance, a levé 4 M$ en décembre 2026 | Conflit direct |

**Recommandation : Intendant.** C'est le seul nom qui dit à la fois quoi (agir pour le compte de l'entreprise) et comment (dans un cadre, en rendant des comptes). Il se décline bien : « Intendant Documents », « Intendant Données », commande `intendant`.

### Avant d'adopter le nom
1. Recherche d'antériorité **INPI, EUIPO et WIPO** en classes 9 et 42. La recherche web ci-dessus ne remplace pas cette vérification.
2. Disponibilité des domaines (`.fr`, `.eu`, `.io`) et de l'organisation GitHub.
3. Dépôt de la marque si le projet devient commercial.

### Impact technique du renommage
Environ 92 fichiers de `src/` et 83 fichiers ailleurs (front, déploiement, CI) contiennent « morphic » :

- le paquet Python `morphic` et la commande `morphic` ;
- les variables `MORPHIC_*` et les attributs OpenTelemetry `morphic.*` ;
- les images et services Compose, le dépôt `morphic-ai` et la documentation.

Le changement est mécanique, mais il casse la compatibilité. Il reste sans risque tant qu'il n'existe qu'une démo : aucun client et aucune donnée à migrer. Le journal d'audit chaîné garde ses anciennes entrées telles quelles.

**Proposition** : une story dédiée « renommage », avec son ADR, faite **maintenant**, avant S16. Plus on attend, plus il y a de code, de démos et d'articles à reprendre.

## 7. Plan proposé

| Priorité | Action | Où |
|---|---|---|
| 1 | Choisir le nom, vérifier l'antériorité, renommer le code et le dépôt | Nouvelle story, avant S16 |
| 1 | Mémoire des corrections par fournisseur | S16 à S18 (mettre à jour les DoR) |
| 1 | Profil souverain : hébergement FR et modèle Mistral ou local démontrés | S24 à S26 (DoR) + ADR |
| 2 | Matrice des garde-fous dans la console | S23 |
| 2 | Serveur MCP avancé avant les brouillons ERP | Ordre S19 / S20 |
| 2 | Diagnostic de préparation des données et centre de confiance | Kit d'avant-vente (S27) |
| 3 | Notifications Teams/Slack de la file de validation | S18 ou extension |
| 3 | Webhooks sortants signés ; tâches planifiées dans le socle | Backlog (règle de trois) |
| 3 | Offre type et grille de prix | `09-methodologie-client.md` |

## 8. Décisions prises le 2026-12-11
- **Nom : Intendant** ([ADR-0018](../adr/0018-renommage-en-intendant.md)), renommage fait avant S16.
- **Reprendre aussi le commercial et le travail d'équipe** de morphic.io, avec nos règles : produits [E. Commercial](../../cadrage/13-produit-commercial.md) et [F. Espace de travail](../../cadrage/14-produit-espace-de-travail.md), socle [contexte, mémoire, agents et intégrations](../../cadrage/15-socle-contexte-agents-integrations.md), **après le jalon v1** (D19).
- **CRM** : connecteurs vers le CRM du client + objets légers (D20).
- **Modèle économique** : déploiement dédié d'abord, puis SaaS mutualisé ([offre](../../cadrage/16-offre-et-saas.md), D21).
- Les recommandations de priorité 1 qui touchent le noyau (mémoire fournisseur en S16 à S18, profil souverain en S24 à S26, matrice des garde-fous en S23) restent à intégrer aux DoR de ces stories.


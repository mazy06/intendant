# 05 — Produit C. Connaissances et demandes

> Regroupe les anciens modules Assistant de connaissances, Support N1 et Demandes entrantes (archivés dans [archive/](archive/)). **Construit après le jalon v1**, selon le temps disponible. L'intégration des outils de ticketing est détaillée dans [07-integration-ticketing.md](07-integration-ticketing.md).

## 1. Problème et valeur
L'information est dispersée entre outils, BU et langues ; les boîtes partagées et les outils de ticketing reçoivent des demandes répétitives et mal routées ; les équipes support répondent sans cesse aux mêmes questions.

**Valeur :** comprendre chaque demande (question d'un salarié, ticket, email), la router vers la bonne équipe de la bonne BU, et y répondre avec des sources quand c'est possible.

## 2. Mécanique commune
```
Entrée (question chat, ticket, email de boîte partagée)
→ compréhension : intention, urgence, langue, UO concernée, informations extraites
→ recherche dans le service de connaissances (filtrée par droits et par UO)
→ selon le canal et la politique :
   • réponse sourcée (assistant)
   • brouillon cité pour l'agent / réponse automatique autorisée (support)
   • routage, étiquetage, création de ticket, transmission au produit A (demandes entrantes)
→ escalade avec résumé si sources insuffisantes ou cas sensible → audit + métriques
```
Trois **canaux** partagent la même compréhension, la même recherche et le même routage.

## 3. Utilisateurs
Tous les salariés (assistant) ; agents support N1 / N2 ; gestionnaires de boîtes partagées ; responsables support ; propriétaires de contenus (RH, IT, qualité, juridique).

## 4. Périmètre

### Étape C1 — Assistant de connaissances
- Connecteurs : SharePoint ou Drive, Confluence ou Notion, dossier de fichiers ; **audit des permissions avant indexation** (documents trop ouverts).
- Réponses citées, refus sans source, priorité aux sources de l'UO de l'utilisateur, recherche multilingue.
- Interface web et Teams ou Slack.

### Étape C2 — Support
- Branchement de l'outil de ticketing selon ses capacités : au départ, adaptateurs natifs + webhook / polling + mode assistant (voir [07-integration-ticketing.md](07-integration-ticketing.md)).
- Classification, brouillon cité en note interne, escalade résumée.

### Étape C3 — Demandes entrantes
- Boîtes partagées Microsoft 365 / Google Workspace : classification, routage vers la bonne UO, extraction, transmission des factures au produit A.

### Backlog
- Réponses automatiques par catégorie ; détection des contradictions entre sources ; rapport des lacunes de documentation ; recherche d'expertises ; détection d'hameçonnage et de fraude au président ; adaptateurs déclaratifs et agent relais.

### Hors périmètre
- Décisions à impact sur une personne (sanction, décision RH, remboursement au-delà d'un plafond). Indexation des messageries personnelles.

## 5. Adaptation
Sources par UO et priorités ; outils de ticketing et boîtes par UO ; catégories, règles de routage, équipes, horaires et fuseaux ; ton, signature, langue, mention de transparence IA ; catégories éligibles à l'automatique.

## 6. Sécurité

| Menace (STRIDE) | Exemple | Contrôle |
|---|---|---|
| Usurpation | Email imitant un dirigeant | Aucune action sensible déclenchée par un email ; détection en backlog |
| Altération | Ticket ou email contenant des instructions | Contenu non fiable, jamais interprété comme instruction ; tests d'injection |
| Répudiation | Réponse envoyée contestée | Audit, mention « généré par IA », brouillon validé par un agent |
| Divulgation | Document RH trouvé via l'assistant ; information d'un autre client | **Filtrage par droits à la recherche**, synchronisation des retraits de droits, cloisonnement par UO |
| Déni de service | Inondation de tickets | Quotas, priorisation |
| Élévation de privilège | Action outillée hors politique | Actions déclarées par catégorie, validation humaine par défaut |

## 7. Indicateurs (hypothèses à vérifier)

| Indicateur | Hypothèse cible |
|---|---|
| Fidélité aux sources | ≥ 95 % |
| Fuite de droits sur le jeu d'isolation | 0 |
| Brouillons envoyés sans modification majeure | ≥ 50 % |
| Exactitude du routage vers la bonne UO | ≥ 95 % |
| Délai de première réponse | nette baisse, à chiffrer |

## 8. Critères d'acceptation
- Base de connaissances du groupe fictif avec documents contradictoires, obsolètes et mal partagés.
- Trois outils de ticketing branchés par trois modes différents (critères dans [07-integration-ticketing.md](07-integration-ticketing.md)), atteignable progressivement.
- Scores ventilés par langue et par UO.

## 9. Compétences FDE développées
RAG en production (droits, fraîcheur, multilingue), intégration d'outils hétérogènes, routage dans une organisation complexe, conduite du changement auprès d'équipes support.

## Annexe — Option G. Appels d'offres
Combinaison des produits A (lecture de documents longs) et C (recherche dans une bibliothèque de réponses), avec export dans les gabarits du client. Fiche d'origine conservée dans [archive/06-module-appels-offres.md](archive/06-module-appels-offres.md). Non planifié.

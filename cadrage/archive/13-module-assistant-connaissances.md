# 13 — Module Assistant de connaissances interne

## 1. Problème et valeur
Dans un groupe multi-BU, l'information est dispersée entre intranets, SharePoint, Confluence, drives, wikis et messageries, souvent dans plusieurs langues. Les salariés passent un temps important à chercher, redemandent aux collègues ou refont un travail déjà fait dans une autre BU.

**Valeur :** une seule question, une réponse sourcée qui puise dans toutes les sources auxquelles l'utilisateur a droit, dans sa langue. C'est le cas d'usage le plus demandé et la meilleure porte d'entrée dans une organisation.

Différence avec le module Support N1 : le Support traite des **tickets** avec un circuit d'escalade ; l'Assistant répond à des **questions libres** de salariés sur toutes les sources internes. Ils partagent le service de connaissances du socle.

## 2. Utilisateurs
Tous les salariés ; les équipes qui publient de la documentation (RH, IT, qualité, juridique) ; les nouveaux arrivants.

## 3. Périmètre fonctionnel

### MVP
- Connecteurs : SharePoint ou Drive, Confluence ou Notion, dossier de fichiers.
- Réponse avec citations, lien vers la source, date de mise à jour ; refus si aucune source.
- **Respect strict des droits de la source** (synchronisation des permissions).
- Priorité aux sources de l'UO de l'utilisateur, puis aux sources groupe (ex. une question sur les congés renvoie la politique de son pays).
- Recherche multilingue : question en français, source en allemand, réponse en français avec la citation d'origine.
- Interface web et Teams ou Slack.

### V1
- Détection des contradictions entre sources (deux politiques de voyage différentes) et signalement aux propriétaires.
- Parcours d'intégration des nouveaux arrivants par BU et par poste.
- Statistiques des questions sans réponse : liste de documents à créer.
- Recherche de personnes et d'expertises (« qui connaît le client X dans le groupe ? ») à partir des données autorisées.

### V2
- Synthèse de dossiers (« résume l'historique du projet Y »).
- Recherche dans les enregistrements de réunions si autorisé.

### Hors périmètre
- Accès aux messageries personnelles. Indexation de données RH individuelles.

## 4. Points d'adaptation
Sources par UO, priorités de sources, langues, sources exclues, propriétaires de contenus, mentions obligatoires.

## 5. Sécurité spécifique
- Le risque principal est la **sur-exposition** : des documents mal partagés à la source deviennent trouvables. Prévoir un **audit des permissions avant indexation** (rapport des documents trop ouverts) et une liste d'exclusion.
- Synchronisation des retraits de droits en moins de 15 minutes, suppression de l'index quand la source est supprimée.
- Les documents restent dans leur région de résidence ; la recherche inter-régions ne remonte que les métadonnées autorisées.

## 6. Indicateurs
| Indicateur | Cible MVP |
|---|---|
| Fidélité aux sources | ≥ 95 % |
| Fuite de droits sur le jeu de test d'isolation | 0 |
| Questions avec réponse utile (retour utilisateur) | ≥ 70 % |
| Utilisateurs actifs hebdomadaires / utilisateurs ouverts | ≥ 40 % après 2 mois |

## 7. Compétences FDE développées
RAG à grande échelle, synchronisation des permissions, recherche multilingue, gouvernance documentaire.

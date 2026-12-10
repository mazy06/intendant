# 14 — Module Tri et traitement des demandes entrantes

## 1. Problème et valeur
Les boîtes partagées (`compta@`, `achats@`, `rh@`, `commandes@`, `contact@`) et les formulaires reçoivent des centaines de messages par jour, mélangeant factures, relances, réclamations, commandes et spam. Le tri manuel retarde tout le reste.

**Valeur :** chaque message est compris, classé, enrichi et routé vers la bonne équipe, de la bonne BU, avec les informations extraites et une action proposée. C'est une porte d'entrée naturelle vers les autres modules (Extraction, Support, Contrats).

## 2. Utilisateurs
Gestionnaires de boîtes partagées, assistants, équipes ADV (administration des ventes), comptabilité fournisseurs, RH.

## 3. Périmètre fonctionnel

### MVP
- Connexion à des boîtes partagées (Microsoft 365, Google Workspace, IMAP).
- Classification par intention (facture, relance, commande, réclamation, demande d'information, candidature, spam) et urgence.
- **Routage vers la bonne UO** : détection de l'entité ou de la BU concernée (destinataire, référence client, numéro de commande, langue, pays).
- Extraction des informations clés (références, montants, dates, interlocuteur).
- Actions selon la politique : déplacer dans un dossier, étiqueter, créer un ticket, transmettre au module Extraction, proposer un brouillon de réponse.
- Tableau de bord des volumes et délais par catégorie et par UO.

### V1
- Rapprochement avec les systèmes (le client existe-t-il dans le CRM, la commande dans l'ERP ?).
- Réponses automatiques pour les catégories autorisées (accusé de réception enrichi, statut de commande).
- Détection des relances et du sentiment négatif pour priorisation.
- Formulaires web et dépôts de fichiers comme sources supplémentaires.

### V2
- Détection d'hameçonnage et de fraude au président (changement de coordonnées bancaires, urgence inhabituelle) avec alerte à la sécurité.

## 4. Points d'adaptation
Boîtes, catégories, règles de routage vers les UO, équipes destinataires, horaires, actions autorisées par catégorie, modèles de réponse par langue.

## 5. Sécurité spécifique
- Les emails sont le premier vecteur d'**injection indirecte** et de fraude : aucun contenu d'email ne déclenche une action sensible sans validation.
- Pièces jointes analysées dans un environnement isolé ; types de fichiers autorisés limités.
- Accès aux boîtes avec un compte applicatif limité aux boîtes déclarées.

## 6. Indicateurs
| Indicateur | Cible MVP |
|---|---|
| Exactitude de la classification | ≥ 92 % |
| Exactitude du routage vers la bonne UO | ≥ 95 % |
| Délai moyen avant prise en charge | −60 % |
| Messages frauduleux du jeu de test signalés | 100 % |

## 7. Compétences FDE développées
Intégration Microsoft 365 et Google Workspace, conception de règles de routage dans une organisation complexe, sécurité de la messagerie.

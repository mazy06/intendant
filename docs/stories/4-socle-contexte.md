# Étape 4 — Socle de contexte et d’intégrations

Proposition de découpage pour l’[épopée #63](https://github.com/mazy06/intendant/issues/63), après le jalon v1. Le [cadrage](../../cadrage/15-socle-contexte-agents-integrations.md) place au premier plan les besoins communs aux produits Documents, Connaissances et Commercial.

| Tranche | Scénario de sortie | Dépendances |
| --- | --- | --- |
| Référentiel sourcé | Deux sources renseignent le même fournisseur. Un lecteur ne voit que les valeurs dont il peut consulter la source. Une révocation retire la valeur à la lecture suivante. Une fusion incertaine exige une validation humaine. | Modèles du noyau partagé, droits actuels par UO et index S30. |
| Mémoire d’organisation | Une correction approuvée est disponible comme exemple dans la même UO. Son effacement la retire des usages futurs. Une règle proposée reste inactive jusqu’à son approbation. | Mémoire fournisseur, parcours S18 et référentiel sourcé. |
| Garde-fous et agents déclarés | Une UO qui interdit une action prime sur un agent qui la déclare autorisée. Une action soumise à approbation crée une demande sans exécuter l’écriture. Un agent est ajouté par configuration et validé par le schéma. | Console de gouvernance, déclaration de pack et circuit d’approbation. |
| Connecteurs et MCP | Un connecteur CRM et un connecteur collaboratif passent leur suite de contrat. Le webhook signé refuse un rejeu. Le serveur MCP applique les droits du compte et la décision effective de l’action. | Garde-fous, connecteur Drive S32, OAuth et outils MCP existants. |

Pour la première tranche, l’entité fournisseur et une valeur de référence issue d’une facture suffisent à démontrer la provenance, la séparation entre deux UO et le retrait d’un droit. La sélection des premiers connecteurs d’écriture dépend du périmètre et des systèmes retenus pour E1.

## Contexte fournisseur sur des factures approuvées

`GET /v1/pieces-recues/{piece_id}/contexte-fournisseur` prend une facture approuvée comme point de départ. La recherche utilise un index SQLite ou PostgreSQL par numéro de TVA normalisé, unité et type de pièce. La requête retourne jusqu’à vingt autres factures par page, avec `page_suivante` pour poursuivre. Le paramètre facultatif `sources` reste disponible pour consulter jusqu’à dix pièces précises.

Chaque observation indique le nom et le numéro de TVA du fournisseur, la pièce d’origine, sa référence, son unité et son connecteur. La réponse indique l’heure de lecture. Les droits et les types de facture autorisés sont recalculés à chaque requête. `a_verifier` signale les divergences de nom encore ouvertes sur la page courante, facture de départ comprise.

La première recherche reprend les traitements existants. Ensuite, les écritures et les suppressions de checkpoints signalent les traitements à réindexer dans la même transaction. Une lecture ordinaire consulte l’index et une mise à jour reprend uniquement les traitements signalés. Si une mise à jour échoue, elle reste à reprendre lors d’une lecture ultérieure.

Dans **Pièces reçues**, ouvrez l’étape **Validation** d’une facture approuvée, puis **Consulter le contexte fournisseur**. Les résultats incluent les autres factures approuvées du fournisseur dans les unités autorisées, indépendamment des filtres et de la pagination de **Pièces reçues**. Chaque résultat donne la référence et l’unité de sa facture et permet d’ouvrir les autres pièces sources.

Pour une divergence, **Examiner la divergence** ouvre les deux noms et références. Un valideur habilité sur les deux factures peut retenir l’un des noms observés avec un motif. La décision conserve les libellés, références et unités d’origine, ainsi que l’auteur et la date. La décision porte sur cette paire et cette version des preuves. Les écritures dans les pièces et dans l’ERP relèvent de leurs propres parcours. À la lecture, les deux factures doivent toujours être consultables pour afficher la décision.

## Sources de synchronisation des factures

Dans **Factures**, l’icône de réglage ouvre le choix de la source par unité. Le rôle `administrateur_gouvernance` peut enregistrer une source et lancer une relève. La sélection d’une source distante remplace le dépôt par dossier de l’unité, tandis que les boîtes IMAP continuent leur relève habituelle.

**Dossier local** ouvre le sélecteur du système et affiche le nom du dossier choisi. **Importer les pièces** envoie les PDF, XML et images compatibles à la racine du dossier, avec une limite de 20 Mio par fichier. L’import passe par les contrôles d’ingestion et de dédoublonnage de l’unité. Il se lance depuis le navigateur à chaque import. La relève des dépôts déjà configurés côté serveur reste disponible avec **Synchroniser maintenant**.

Pour ajouter une connexion distante, montez en lecture seule le fichier désigné par `INTENDANT_DOCUMENT_SOURCE_PROFILES` dans les services qui lancent la relève. Les chemins des identifiants sont des chemins internes à ces services. Chaque profil correspond à une unité et à un dossier préparés côté serveur.

```json
[
  {
    "uo": "exemple-france/bu-services",
    "id": "drive-comptabilite",
    "nom": "Dépôt comptabilité",
    "type": "google-drive",
    "connexion": {"dossier": "IDENTIFIANT_DU_DOSSIER", "identifiants": "/run/sources/drive.json"}
  },
  {
    "uo": "exemple-france/bu-services",
    "id": "sftp-comptabilite",
    "nom": "Serveur comptabilité",
    "type": "sftp",
    "connexion": {
      "hote": "sftp.exemple.test",
      "port": 22,
      "utilisateur": "intendant",
      "dossier": "/factures",
      "cle_privee": "/run/sources/sftp.key",
      "known_hosts": "/run/sources/known_hosts"
    }
  }
]
```

Le compte Drive dispose d’un accès en lecture au dossier préparé. La relève prend les fichiers binaires à sa racine. Pour le serveur SFTP, **Se connecter et choisir un dossier** ouvre le navigateur et son terminal de navigation. `ls`, `pwd` et `cd` parcourent la racine du profil. Le compte SFTP est limité au dossier de dépôt et la clé d’hôte doit déjà figurer dans `known_hosts`. Les fichiers distants restent en place et les doublons sont filtrés à l’ingestion. L’activation d’une source prépare la prochaine relève. **Synchroniser maintenant** lance une relève ponctuelle de la source choisie.

SharePoint et OneDrive professionnel utilisent le même profil Microsoft Graph. Créez une application Microsoft Entra, donnez-lui un accès en lecture au site ou aux fichiers concernés, et gardez le secret dans un fichier monté côté serveur. Les paramètres attendent un identifiant de bibliothèque et un identifiant de dossier Microsoft Graph.

```json
{
  "uo": "exemple-france/bu-services",
  "id": "sharepoint-comptabilite",
  "nom": "Bibliothèque comptabilité",
  "type": "sharepoint",
  "connexion": {
    "locataire": "UUID_DU_LOCATAIRE",
    "application": "UUID_DE_L_APPLICATION",
    "secret_fichier": "/run/sources/microsoft-secret",
    "bibliotheque": "ID_DE_LA_BIBLIOTHEQUE",
    "dossier": "ID_DU_DOSSIER"
  }
}
```

Le type `onedrive` sélectionne une bibliothèque OneDrive professionnel. La relève Microsoft lit les fichiers du dossier prévu par le profil et écarte les liens vers d’autres bibliothèques. [Autorisations ciblées Microsoft Graph](https://learn.microsoft.com/en-us/graph/permissions-selected-overview)

## Secteurs et modules par unité

Dans la barre latérale, sélectionnez l’**Unité active** pour adapter le menu de la console. Dans **Secteurs et métiers**, un administrateur de gouvernance peut enregistrer le secteur de cette unité. Les unités descendantes héritent du choix le plus proche. Une BU peut sélectionner son propre secteur ou rétablir l’héritage.

**Factures** et **Connaissances** sont communs à tous les secteurs. Une unité dotée d’un secteur effectif affiche aussi son registre sous **Activité métier**. Les profils ouvrent respectivement les registres Sinistres, Approvisionnements, Missions clients, Clôtures financières, Chantiers, Ordres de fabrication et Commandes clients.

Les dossiers du registre sont propres à l’unité active. Les comptes habilités à consulter cette unité peuvent les voir. Les administrateurs de gouvernance peuvent créer un dossier et modifier son étape. Un changement de secteur rend le registre précédent indisponible pour cette unité. Ses dossiers redeviennent consultables si le secteur correspondant est réactivé.

La démo Docker locale ajoute l’organisation `exemple-metiers` à l’annuaire de l’administrateur local. Elle comprend une BU pour chacun des sept secteurs et 29 dossiers répartis entre leurs différentes étapes. Changez l’**Unité active** dans la barre latérale pour passer d’un registre à l’autre. Le démarrage de la démo ajoute les exemples manquants et conserve les étapes déjà modifiées.

# 17 — Intégration des outils de ticketing

> Objectif : **chaque organisation, et chaque BU, doit pouvoir brancher n'importe quel outil de ticketing**, qu'il s'agisse d'un SaaS du marché, d'un outil on-prem derrière un pare-feu ou d'un outil maison sans API. Le mode de connexion s'adapte à ce que l'outil permet ; le produit C. Connaissances et demandes, lui, ne change pas.
>
> **Phasage (décision D10).** Au début : adaptateur natif Zammad, entrée par webhook avec réconciliation par polling, sortie par API ou **mode assistant**. Adaptateurs déclaratifs, pont canonique et agent relais (Rust) arrivent ensuite, après 2 ou 3 adaptateurs natifs, quand on sait ce qu'il faut vraiment abstraire.
>
> Ce cadre sert d'abord au ticketing, mais le même principe s'applique aux autres catégories de connecteurs (ERP, GED, messagerie). Voir [01-socle-commun.md](01-socle-commun.md).

## 1. Principe : séparer « recevoir » et « agir »

Un outil de ticketing est intégré sur deux axes indépendants :

| Axe | Question | Exemples de réponses |
|---|---|---|
| **Entrée** | Comment la plateforme apprend qu'un ticket est créé ou modifié ? | Webhook, polling d'API, bus d'événements, email, export de fichiers |
| **Sortie** | Comment la plateforme agit sur un ticket (commentaire, statut, assignation) ? | API directe, API via proxy ou agent relais, email, outil d'automatisation du client, import de fichiers |

On choisit le meilleur mode disponible **pour chaque axe séparément**. Un outil peut par exemple envoyer des webhooks mais n'accepter les écritures que via la passerelle d'API du client.

## 2. Modèle canonique

### 2.1 Objet `Ticket`
| Champ | Description |
|---|---|
| `id_externe`, `url` | Identifiant et lien dans l'outil source |
| `uo` | Unité organisationnelle propriétaire |
| `titre`, `description` | Contenu initial |
| `demandeur` | Identité (masquée selon la politique) |
| `statut` | Statut canonique (`nouveau`, `ouvert`, `en_attente`, `resolu`, `ferme`) + statut d'origine |
| `priorite`, `categorie`, `tags` | Valeurs canoniques + valeurs d'origine |
| `assigne`, `equipe` | Agent et équipe |
| `canal` | Email, portail, téléphone, chat |
| `langue` | Détectée ou déclarée |
| `messages[]` | Historique : auteur, public / interne, date, contenu, pièces jointes |
| `sla` | Échéances si l'outil les expose |
| `champs_personnalises` | Dictionnaire libre, mappé par le pack |

### 2.2 Événements canoniques
`ticket.cree`, `ticket.modifie`, `message.ajoute`, `statut.change`, `assignation.change`, `ticket.supprime`.

### 2.3 Actions canoniques
`commenter_interne`, `commenter_public`, `changer_statut`, `assigner`, `etiqueter`, `modifier_champ`, `lier_ticket`, `creer_ticket`.

Le mapping entre statuts, priorités, catégories et champs de l'outil et le modèle canonique est décrit **dans le pack de chaque UO**.

## 3. Modes d'intégration

### 3.1 Entrée (recevoir les événements)

| Mode | Quand l'utiliser | Latence | Points d'attention |
|---|---|---|---|
| **Webhook natif** | L'outil sait appeler une URL à chaque événement | Secondes | Vérification de signature, réponse rapide puis traitement asynchrone, rattrapage des événements perdus |
| **Polling d'API** | API disponible mais pas de webhook, ou webhooks non fiables | 1 à 5 min | Curseur incrémental (date de modification, jeton de pagination), respect des quotas |
| **Bus d'événements** | Le client publie déjà ses événements (Kafka, files cloud, Event Grid) | Secondes | Abonnement en lecture seule, schéma des messages |
| **Email** | Outil sans API ; notifications par email activables | Minutes | Analyse des emails de notification, identification du ticket par l'objet |
| **Export de fichiers** | Outil maison ou ancien ; export CSV planifié (SFTP, dossier partagé) | Heures | Différentiel entre deux exports, pas de temps réel |
| **Lecture de base** | Outil on-prem dont la base est accessible en lecture (réplica) | Minutes | Accord de l'éditeur ou de l'IT, compte en lecture seule, schéma non garanti |

### 3.2 Sortie (agir sur les tickets)

| Mode | Quand l'utiliser | Points d'attention |
|---|---|---|
| **API directe** (REST, GraphQL, SOAP) | Outil accessible depuis la plateforme | OAuth avec droits minimaux, quotas, idempotence |
| **API via proxy ou passerelle du client** | Le client impose de passer par son API gateway ou son reverse proxy | Authentification mTLS ou jeton de la passerelle, liste blanche des routes |
| **Agent relais** | Outil on-prem derrière un pare-feu, sans ouverture de port entrant | Petit binaire déployé chez le client, **connexion sortante uniquement** vers la plateforme, exécute localement les appels autorisés |
| **Outil d'automatisation du client** (n8n, Make, Power Automate, MuleSoft…) | Le client a déjà ses flux d'intégration et préfère les garder | La plateforme émet un webhook sortant au format canonique ; le flux du client fait l'action |
| **Email** | L'outil accepte des commandes ou réponses par email | Adresse dédiée, format de commande, confirmation de prise en compte |
| **Import de fichiers** | Outil acceptant des imports planifiés | Pas de temps réel, journal de rejet |
| **Aucune écriture** | Outil fermé ou écriture refusée par le client | Mode **assistant** : les brouillons et suggestions s'affichent dans l'interface de la plateforme ou dans Teams / Slack, avec lien vers le ticket ; l'agent humain recopie |

L'automatisation d'interface (robot qui clique dans l'outil) est **exclue par défaut** : fragile, difficile à sécuriser. Elle n'est envisagée qu'en dernier recours, avec accord écrit du client.

### 3.3 Arbre de décision

```
L'outil a-t-il une API accessible depuis la plateforme ?
├── Oui → API directe
│         └── Webhooks disponibles et fiables ? Oui → webhook + rattrapage par polling / Non → polling
├── Oui, mais seulement via la passerelle du client → API via proxy (+ webhook ou polling via le même chemin)
├── Oui, mais seulement sur le réseau interne → agent relais
└── Non
    ├── Le client a un outil d'automatisation branché dessus → webhooks canoniques entrants / sortants
    ├── Notifications et commandes par email → email
    ├── Exports / imports de fichiers → fichiers
    └── Rien → entrée par email ou export, sortie en mode assistant
```

## 4. Trois façons de construire un adaptateur

| Type | Pour quoi | Effort pour un nouvel outil |
|---|---|---|
| **Adaptateur natif** (code Python) | Outils courants : Zendesk, Freshdesk, Jira Service Management, ServiceNow, Zammad, GLPI, HubSpot, Salesforce Service Cloud, Intercom, GitHub / GitLab issues | Écrit une fois, réutilisé par tous les clients |
| **Adaptateur déclaratif** (YAML) | Tout outil disposant d'une API REST documentée | Quelques heures, **sans code** : authentification, routes, pagination, mapping des champs, format et signature des webhooks |
| **Pont canonique** | Outils sans API exploitable, ou intégrés par l'outil d'automatisation du client | Le client ou son intégrateur fait le mapping de son côté ; la plateforme publie le contrat |

### 4.1 Exemple d'adaptateur déclaratif
```yaml
# packs/exemple-groupe/connectors/ticketing-outil-maison.yaml
category: ticketing
name: outil-maison-it
base_url: https://tickets.exemple.internal/api/v2
transport: relay            # direct | proxy | relay
auth:
  type: oauth2_client_credentials
  token_url: https://sso.exemple.internal/token
  scopes: [tickets.read, tickets.comment]
  secret: vault://exemple/outil-maison
inbound:
  mode: webhook
  signature: { type: hmac_sha256, header: X-Signature, secret: vault://exemple/outil-maison-webhook }
  event_type: $.event
  events:
    ticket.cree: "issue_created"
    message.ajoute: "comment_added"
  fallback_polling: { every: 10m, updated_since_param: modified_after }
read:
  get_ticket: { method: GET, path: "/issues/{id}" }
  list_updated: { method: GET, path: "/issues", pagination: { type: cursor, field: $.next } }
actions:
  commenter_interne: { method: POST, path: "/issues/{id}/notes", body: { text: "{{contenu}}", private: true } }
  changer_statut: { method: PATCH, path: "/issues/{id}", body: { state: "{{statut_externe}}" } }
mapping:
  titre: $.subject
  description: $.body
  statut:
    source: $.state
    values: { open: ouvert, waiting: en_attente, done: resolu, closed: ferme }
  priorite: { source: $.prio, values: { "1": haute, "2": moyenne, "3": basse } }
  champs_personnalises:
    site: $.custom.location
```

### 4.2 Génération assistée
- `cli connector new --from-openapi spec.yaml` : génère un brouillon d'adaptateur déclaratif à partir de la spécification OpenAPI de l'outil.
- `cli connector new --category ticketing --name xyz` : squelette d'adaptateur natif avec tests de contrat.

### 4.3 Agent relais
- Binaire unique et léger, **candidat naturel pour Rust** (cohérent avec la décision D1) : faible empreinte, pas de dépendances à installer chez le client.
- Connexion sortante vers la plateforme (WebSocket ou gRPC sur TLS mutuel) ; aucun port entrant.
- N'exécute que les routes autorisées par sa configuration locale, signée ; le client peut la lire et l'auditer.
- Journal local des appels, consultable par l'IT du client.

## 5. Matrice de capacités et dégradation gracieuse

Chaque adaptateur **déclare ses capacités**. Le produit C (canal support) lit cette déclaration et adapte son comportement ; il ne suppose jamais qu'une capacité existe.

| Capacité | Si absente, le produit… |
|---|---|
| `evenements_temps_reel` | passe en polling ou en traitement par lots, et affiche le délai attendu |
| `lire_historique` | travaille sur le dernier message seulement, avec une confiance réduite |
| `commenter_interne` | dépose le brouillon dans la plateforme ou dans Teams / Slack avec un lien vers le ticket |
| `commenter_public` | désactive la réponse automatique, garde le brouillon pour l'agent |
| `changer_statut`, `assigner` | propose l'action à l'humain au lieu de l'exécuter |
| `champs_personnalises` | stocke la classification dans la plateforme et l'affiche dans son interface |
| `pieces_jointes` | signale la présence de pièces non analysées |
| `sla` | calcule les échéances à partir des règles du pack |

La console de gouvernance affiche, pour chaque UO, l'outil branché, les modes utilisés et les capacités disponibles.

## 6. Fiabilité

| Problème | Parade |
|---|---|
| Webhook reçu deux fois | Déduplication par identifiant d'événement ; actions idempotentes |
| Webhook perdu (panne, redéploiement) | **Réconciliation périodique** par polling sur les tickets modifiés ; aucun mode ne repose sur le seul webhook |
| Événements dans le désordre | Traitement par ticket, comparaison des dates de modification, relecture de l'état courant avant action |
| Outil lent ou indisponible | Accusé de réception immédiat du webhook, traitement asynchrone, nouvelles tentatives avec délai croissant, file des échecs (dead letter) rejouable |
| Quotas d'API | Limiteur de débit par connecteur et par UO, priorité aux tickets urgents |
| Changement de version de l'API | Version épinglée dans l'adaptateur, tests de contrat quotidiens contre un bac à sable de l'outil quand il existe |
| Agent relais déconnecté | Mise en file côté plateforme, alerte, reprise automatique |

## 7. Sécurité

- **Webhooks entrants** : signature HMAC vérifiée, horodatage contrôlé (anti-rejeu), URL unique par UO et par connecteur, liste d'adresses IP autorisées si l'outil la publie, limitation de débit, taille maximale du message.
- **Contenu des tickets = contenu non fiable** : jamais interprété comme une instruction (injection de prompt indirecte), voir [02-securite-conformite.md](02-securite-conformite.md).
- **Droits minimaux** : jetons limités aux actions déclarées ; écriture désactivée tant que le pack ne l'autorise pas explicitement.
- **Adaptateurs déclaratifs** : hôtes autorisés en liste blanche pour éviter qu'une configuration ne serve à appeler un service interne non prévu (SSRF) ; pas d'exécution de code dans le YAML.
- **Proxy et agent relais** : TLS mutuel, configuration signée, aucun port entrant chez le client, rotation des certificats.
- **Webhooks sortants** (vers l'outil d'automatisation du client) : signés par la plateforme, contenu minimal, données personnelles masquées selon la politique.
- **Multi-BU** : chaque UO a ses propres secrets et URL ; un événement reçu sur l'URL d'une UO ne peut toucher que les tickets de cette UO.

## 8. Multi-BU

- Chaque UO déclare **un ou plusieurs** outils de ticketing (par exemple ServiceNow pour l'IT groupe, Zendesk pour le support client France, un outil maison en Allemagne).
- Le routage d'un événement vers la bonne UO se fait par l'URL du webhook, l'identifiant de l'instance de l'outil ou une règle de mapping (file, groupe d'agents, marque).
- Grâce au modèle canonique, les tableaux de bord et le reporting consolident tous les outils.
- Un adaptateur écrit pour une BU est disponible pour toutes les autres via le registre.

## 9. Procédure d'intégration d'un nouvel outil

1. **Questionnaire de capacités** (30 min avec l'IT du client) : API ? webhooks ? authentification ? réseau ? quotas ? bac à sable ? outil d'automatisation existant ? contraintes de sécurité ?
2. **Choix des modes** d'entrée et de sortie selon l'arbre de décision.
3. **Adaptateur** : natif existant, déclaratif à écrire, ou pont canonique.
4. **Tests de contrat** : `cli connector test --pack exemple-groupe --ou "Europe/Deutschland" --connector outil-maison-it`.
5. **Mode observation** : lecture seule pendant quelques jours, les suggestions sont comparées aux actions réelles des agents.
6. **Activation progressive** des capacités d'écriture, catégorie par catégorie, via la console.

## 10. Critères d'acceptation
- **Trois outils intégrés par trois modes différents**, avec le même produit C, sans modification de son code :
  - Zammad : adaptateur natif, webhook + réconciliation par polling ;
  - un outil REST fictif : adaptateur déclaratif généré depuis sa spécification OpenAPI ;
  - un outil on-prem fictif sans webhook : entrée par email, sortie via l'agent relais ou en mode assistant.
- Perte simulée de 10 % des webhooks : 100 % des tickets traités grâce à la réconciliation.
- Webhook non signé, rejoué ou destiné à une autre UO : 100 % rejetés.
- Nouvel outil REST intégré en moins d'une journée avec un adaptateur déclaratif.

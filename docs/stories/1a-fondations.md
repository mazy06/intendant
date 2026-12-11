# Bloc 1a — Fondations : découpage en stories

> Source : [roadmap](../../cadrage/10-roadmap.md), bloc 1a (≈ 3,5 semaines). Le bloc dépasse largement 3 jours : il est découpé en tranches verticales, chacune testable de bout en bout.

| # | Story | Contexte | Estimation | Dépend de | Issue |
|---|---|---|---|---|---|
| S0 | Dépôt, outillage qualité, CI, ADR fondateurs | (tous) | 1 j | — | [#1](https://github.com/mazy06/morphic-ai/issues/1) |
| **S1** | **Configuration effective d'une UO, avec l'origine de chaque valeur, et refus des surcharges interdites** | `organisation` | 2,5 j | S0 | [#2](https://github.com/mazy06/morphic-ai/issues/2) |
| S2 | Validation du pack par JSON Schema versionné ; résolution `env://` et `vault://` | `organisation` | 2 j | S1 | [#3](https://github.com/mazy06/morphic-ai/issues/3) |
| S3 | Import de l'arbre des UO et des utilisateurs depuis un export SCIM ; cohérence avec les surcharges | `organisation` | 2,5 j | S1 | [#4](https://github.com/mazy06/morphic-ai/issues/4) |
| S4 | Journal d'audit chaîné (hash précédent) et traces OpenTelemetry | `socle` | 2 j | S0 | [#5](https://github.com/mazy06/morphic-ai/issues/5) |
| S5 | Passerelle LLM : port, routage par UO et confidentialité, coût par UO, budgets avec coupure, adaptateur compatible OpenAI | `socle` | 3 j | S1, S4 | [#6](https://github.com/mazy06/morphic-ai/issues/6) |
| S6 | Orchestration LangGraph minimale : `WorkflowRunner`, checkpointer Postgres, pause et reprise | `socle` | 2,5 j | S4 | [#7](https://github.com/mazy06/morphic-ai/issues/7) |
| S7 | `docker compose` : Postgres + pgvector, Redis, Langfuse ; API FastAPI (santé, OpenAPI) | `socle` | 1,5 j | S0 | [#8](https://github.com/mazy06/morphic-ai/issues/8) |
| S8 | Squelette Angular : connexion OIDC + PKCE, client généré, écran « configuration effective d'une UO » | `frontend` | 3 j | S1, S7 | [#9](https://github.com/mazy06/morphic-ai/issues/9) |

Chaque story est suivie dans son issue GitHub, avec sa Definition of Done ; une PR qui la livre contient « Closes #n ».

Total ≈ 20 jours de travail, cohérent avec 3,5 semaines.

---

## [S1] Configuration effective d'une UO

**En tant que** référent IT d'une BU du groupe
**je veux** connaître la configuration réellement appliquée à mon UO et l'origine de chaque valeur
**afin de** savoir ce que je peux surcharger et prouver qu'aucune BU n'assouplit une règle du groupe.

**Produit / contexte :** socle / `organisation`
**UO concernées :** toutes ; c'est le mécanisme même de la déclinaison multi-BU.

### Critères d'acceptation
- La configuration effective d'une UO est la fusion des valeurs par défaut, du pack groupe, puis des surcharges de la racine vers la feuille ; chaque valeur indique le fichier qui l'a fixée.
- Une valeur simple : le niveau le plus bas l'emporte.
- Une liste : la surcharge s'ajoute ; elle remplace seulement si elle le demande explicitement.
- Un paramètre de sécurité : une surcharge peut le durcir, jamais l'assouplir. Une surcharge qui assouplit rend le pack **invalide**, avec un message qui nomme le fichier, le paramètre et la valeur héritée.
- Un paramètre verrouillé ne peut pas être modifié plus bas ; toute tentative rend le pack invalide.
- Un budget d'UO ne dépasse pas celui de son parent.
- `intendant pack validate <pack>` sort en code 0 si le pack est valide, en code 1 avec la liste des erreurs sinon.
- `intendant pack resolve <pack> --ou exemple-france/bu-services` affiche la configuration effective et l'origine de chaque valeur.

### Règles et exemples (example mapping)
| Règle | Exemple | Résultat |
|---|---|---|
| Le plus bas l'emporte | groupe `language: fr`, entité DE `language: de` | `de`, origine entité DE |
| Liste ajoutée | groupe `pii_masking: [iban, email]`, BU `[telephone]` | `[iban, email, telephone]` |
| Liste remplacée | BU `sources: {$replace: [intranet-bu]}` | `[intranet-bu]` |
| Plafond : le plus petit est le plus strict | groupe `max_auto_amount: 5000`, entité DE `2000` | `2000` accepté |
| Plafond assoupli | groupe `5000`, BU `8000` | pack invalide |
| Seuil : le plus grand est le plus strict | groupe `auto_validate_threshold: 0.95`, BU `0.90` | pack invalide |
| Valeur égale au parent | groupe `5000`, BU `5000` | accepté (pas d'assouplissement) |
| Liste de sécurité : retrait interdit | groupe `pii_masking: [iban, email]`, BU `{$replace: [iban]}` | pack invalide |
| Verrou | groupe `locked: [audit]`, BU modifie `audit` | pack invalide |
| Budget | groupe 1 000 €, entité 1 500 € | pack invalide |

### Paramètres et règles de fusion
Les règles de fusion ne sont pas codées en dur : une **politique de fusion** déclare, par chemin de paramètre, sa stratégie (`plus_bas_l_emporte` par défaut, `liste_ajout`, `plafond`, `plancher`, `ensemble_croissant`, `budget`). La politique par défaut du produit est versionnée dans le dépôt ; elle couvre les paramètres de l'exemple du cadrage.

### Hors périmètre
Validation par JSON Schema et résolution des secrets (S2) ; arbre importé de l'annuaire (S3) : dans S1, l'arbre est déduit de l'arborescence `overlays/` du pack. `pack diff` (extension).

### Sécurité (STRIDE)
- **Altération / élévation de privilège :** une BU qui assouplit une règle du groupe. Contrôle : pack invalide, testé, et `pack validate` en CI.
- **Divulgation :** `resolve` n'affiche pas de secrets (aucun n'est résolu dans S1 ; S2 les masquera).

### Données de test
Pack `packs/exemple-groupe/` reprenant l'exemple du cadrage ([11](../../cadrage/11-organisation-multi-bu.md) section 3.3), créé dans la story, plus des builders de test.

### Mesure
100 % des assouplissements de la table ci-dessus rejetés.

### Estimation
2,5 jours.

### Hypothèses prises (à confirmer)
1. **Assouplissement = pack invalide**, pas une valeur silencieusement ignorée : le cadrage dit « la CI refuse ».
2. Les chemins verrouillés et les stratégies sont déclarés par chemin complet (`security.pii_masking`).
3. Syntaxe du remplacement de liste : `{$replace: [...]}`.
4. Une UO sans fichier de surcharge hérite simplement de son parent.

---

## [S2] Validation du pack par JSON Schema ; références de secrets

**En tant qu'** intégrateur qui prépare le pack d'un client
**je veux** une erreur précise dès qu'un paramètre est mal typé ou inconnu, ou qu'un secret est mal référencé ou introuvable
**afin de** ne jamais déployer un pack incohérent ni écrire un secret en clair.

**Produit / contexte :** socle / `organisation` — **Issue :** [#3](https://github.com/mazy06/morphic-ai/issues/3)

### Critères d'acceptation
- `pack.yaml` déclare `schema_version` ; chaque fichier du pack est validé contre le JSON Schema de cette version. Une erreur nomme le fichier, le chemin du paramètre et la règle violée ; le pack est invalide (code 1).
- Une version de schéma absente ou inconnue rend le pack invalide, avec les versions supportées.
- Un paramètre inconnu est refusé (pas de faute de frappe silencieuse).
- Une valeur `env://NOM` ou `vault://chemin#clé` est une référence de secret ; une référence mal formée rend le pack invalide.
- À l'exécution, les références sont résolues par un port `SecretResolver` (variables d'environnement, Vault KV v2). Un secret introuvable rend la configuration inutilisable : le message cite la référence, jamais une valeur.
- `intendant pack resolve` affiche les références telles quelles ; avec `--secrets`, il vérifie qu'elles se résolvent et affiche `***`.
- Le schéma documente chaque paramètre : description, valeur par défaut du produit et règle de fusion ; un test garantit sa cohérence avec `defaults.yaml` et `merge_policy.yaml`.

### Règles et exemples
| Règle | Exemple | Résultat |
|---|---|---|
| Type | `max_auto_amount: "beaucoup"` | invalide : nombre attendu |
| Bornes | `auto_validate_threshold: 1.5` | invalide : au plus 1 |
| Paramètre inconnu | `products.documents.max_auto_amout` | invalide : paramètre inconnu |
| Version | `schema_version: 2` | invalide : versions supportées [1] |
| Référence valide | `endpoint: env://ODOO_FR_URL` | accepté |
| Référence mal formée | `env://odoo url`, `vault://secret/odoo` (sans clé) | invalide |
| Secret introuvable | `env://ABSENT` avec `--secrets` | code 2, message citant `env://ABSENT` |
| Masquage | `env://ODOO_FR_URL` défini | `***` |

### Hors périmètre
Rotation des secrets ; autres coffres (AWS Secrets Manager : extension) ; résolution des secrets dans les connecteurs (ils consommeront la configuration d'exécution).

### Sécurité (STRIDE)
- **Divulgation :** valeur d'un secret dans un log, une erreur ou la CLI. Contrôle : type `SecretValue` dont la représentation est `***` ; messages construits sur la référence ; corps des réponses Vault jamais recopiés.
- **Altération :** paramètre inconnu ou mal typé qui désactiverait un contrôle sans bruit. Contrôle : `additionalProperties: false` partout.
- **Usurpation :** jeton Vault lu depuis l'environnement (`VAULT_TOKEN`), jamais depuis le pack.

### Estimation
2 jours.

### Hypothèses prises (à confirmer)
1. Les références sont reconnues à leur préfixe `env://` ou `vault://` sur n'importe quel paramètre texte.
2. Format Vault : `vault://<montage>/<chemin>#<clé>` (moteur KV version 2).
3. `pack validate` ne contacte pas les coffres (la CI n'a pas les secrets) ; la résolution se vérifie avec `pack resolve --secrets`.

## [S3] Import de l'organisation depuis l'annuaire (SCIM 2.0)

**En tant qu'** administrateur du groupe
**je veux** importer les UO et les utilisateurs depuis l'annuaire du client
**afin que** les droits et la configuration suivent la vraie structure de l'entreprise.

**Produit / contexte :** socle / `organisation` — **Issue :** [#4](https://github.com/mazy06/morphic-ai/issues/4)

### Critères d'acceptation
- `intendant directory import <pack> --scim <export>` lit un export SCIM 2.0 (`Users.json`, `Groups.json`, au format `ListResponse`) par le port `DirectorySource`. `directory.yaml` associe un groupe SCIM (son `displayName`) à une UO ; l'annuaire de l'organisation est l'ensemble des UO associées et de leurs ancêtres.
- Un utilisateur actif appartient aux UO de tous ses groupes associés. Son UO de rattachement est déterministe : la plus profonde, puis la première dans l'ordre alphabétique.
- Le résultat est un instantané enregistré de façon atomique (`<pack>/.intendant/annuaire.json`, hors Git, droits 0600). Rejouer le même import ne le modifie pas. Un export incohérent (groupe associé absent, membre inconnu, identifiant en double) fait échouer l'import sans toucher à l'instantané précédent, et liste toutes les erreurs.
- Une fois l'annuaire importé, `pack validate` refuse une surcharge qui vise une UO absente de l'annuaire. Une UO de l'annuaire sans fichier de surcharge hérite de son parent (`pack resolve` l'accepte).
- `intendant directory user <pack> <userName>` affiche les UO d'un utilisateur et son UO de rattachement.

### Règles et exemples
| Règle | Exemple | Résultat |
|---|---|---|
| Rattachement | Alice dans `GRP-FR-SERVICES` (→ `exemple-france/bu-services`) et `GRP-FR-COMPTA` (→ `exemple-france/bu-services/comptabilite`) | rattachée à `exemple-france/bu-services/comptabilite` |
| Égalité de profondeur | Bruno dans `exemple-france/bu-equipements` et `exemple-france/bu-services` | rattaché à `exemple-france/bu-equipements` |
| Héritage | `exemple-france/bu-services/comptabilite` sans fichier | configuration de `bu-services` |
| UO absente | surcharge `overlays/exemple-italia.yaml`, pas d'UO `exemple-italia` dans l'annuaire | pack invalide |
| Inactif | `active: false` | non importé |
| Sans groupe associé | utilisateur d'aucun groupe du mapping | non importé, compté dans le rapport |
| Rejeu | même export deux fois | « annuaire inchangé » |
| Export incohérent | `directory.yaml` cite `GRP-IT` absent de l'export | échec, instantané précédent intact |

### Hors périmètre
Synchronisation SCIM en temps réel (push) ; connecteurs Entra ID / Okta ; groupes imbriqués ; droits par rôle (S5).

### Sécurité (STRIDE)
- **Divulgation :** l'annuaire contient des données personnelles. Contrôles : minimisation (seuls `id`, `userName` et les appartenances sont gardés : pas de nom, téléphone ni adresse) ; instantané hors Git (`.intendant/` avec son propre `.gitignore`), droits 0600 ; les erreurs citent les identifiants SCIM, pas les noms.
- **Altération / déni de service :** l'export est une entrée non fiable. Contrôles : taille maximale par fichier (50 Mo), validation stricte des types, identifiants uniques.
- **Altération de l'état :** un import interrompu laisserait un annuaire à moitié écrit. Contrôle : écriture dans un fichier temporaire puis renommage atomique.

### Données de test
Export fictif `packs/exemple-groupe/annuaire-demo/` (domaine `exemple-industries.test`) : 5 utilisateurs dont un inactif et un sans groupe associé, 4 groupes associés et 1 non associé.

### Estimation
2,5 jours.

### Hypothèses prises (à confirmer)
1. Un groupe SCIM est associé par son `displayName` (ce que voit l'administrateur), pas par son `id` technique.
2. Les groupes imbriqués (membres de type `Group`) sont ignorés et comptés dans le rapport.
3. Sans annuaire importé, `pack validate` ne vérifie pas la cohérence des UO (la CI n'a pas les données personnelles) et le signale.

---

## [S4] Journal d'audit chaîné et traces OpenTelemetry

**En tant que** responsable conformité du client
**je veux** un journal d'audit infalsifiable et des traces de chaque traitement
**afin de** prouver qui a fait quoi, pour quelle UO, et détecter toute altération.

**Produit / contexte :** socle / `socle.audit`, `socle.observabilite` — **Issue :** [#5](https://github.com/mazy06/morphic-ai/issues/5)

### Critères d'acceptation
- Chaque événement d'audit porte le numéro d'ordre, l'horodatage UTC, l'acteur, l'UO (vide pour le groupe), le produit, l'action, le résultat, des compteurs, le hash de l'événement précédent et son propre hash (SHA-256 de tous les champs).
- Actions auditées : import de l'annuaire (accepté ou refusé), consultation d'un membre de l'annuaire, résolution des secrets d'une UO (acceptée ou refusée). Si le journal refuse l'écriture, l'action échoue : aucun secret ni membre n'est rendu.
- `intendant audit verify <pack>` sort en code 0 si la chaîne est intègre et affiche sa tête ; en code 1 en cas de modification, suppression ou insertion d'un événement, ou de ligne illisible. `--ancre <hash>` vérifie qu'une tête notée ailleurs est toujours dans la chaîne : seule cette ancre révèle une troncature ou une réécriture complète de la fin.
- `pack validate`, `pack resolve` (avec ou sans secrets), `directory import` et `directory user` sont tracés en OpenTelemetry avec `intendant.uo` et `intendant.product` en attributs. L'export OTLP (HTTP) suit les variables standard `OTEL_EXPORTER_OTLP_ENDPOINT` ou `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` ; sans elles, aucune trace ne sort du processus.
- Aucune donnée personnelle ni secret dans le journal, les traces et les logs : le domaine de l'audit refuse tout champ hors format d'identifiant (pas d'adresse e-mail, d'espace ni de texte libre) ; les traces n'enregistrent ni message d'exception ni entrée ; un scénario de sécurité le vérifie sur le pack de démonstration.

### Règles et exemples
| Règle | Exemple | Résultat |
|---|---|---|
| Chaînage | événement 2 | `previous_hash` = hash de l'événement 1 |
| Modification | UO de l'événement 2 changée dans le fichier | `contenu modifié (hash invalide)` |
| Suppression | ligne 2 supprimée | `événement n°3 : attendu n°2` |
| Insertion | événement forgé, hash valide, inséré après le 1 | numérotation rompue |
| Troncature | dernier événement supprimé, tête notée | `tête notée absente` |
| Réécriture de la fin | événements 2 et 3 recalculés | intègre sans ancre, altéré avec l'ancre |
| Acteur | `INTENDANT_ACTOR=alice@exemple.test` | action refusée : un acteur est un identifiant (`oidc:<sujet>`, `local:<compte>`) |
| Consultation | `directory user … alice.martin@…` | événement avec l'UO de rattachement, sans l'identifiant demandé |

### Hors périmètre
Stockage WORM externe, export vers un SIEM, tableaux de bord (produit D), métriques et logs structurés OpenTelemetry, base de données (le journal passera en table avec S7).

### Sécurité (STRIDE)
- **Répudiation :** chaque action sensible est attribuée à un acteur et une UO ; l'audit n'a pas d'interrupteur (un journal indisponible bloque l'action).
- **Altération :** chaînage par hash, vérification complète en O(n), ancre externe pour la troncature ; fichier en ajout seul, verrou exclusif, `fsync`, droits 0600, hors Git.
- **Divulgation :** pas de donnée personnelle ni de secret dans le journal, les traces et les logs (domaine strict, attributs de trace en liste fermée, exceptions non enregistrées).

### Données de test
Pack et export SCIM de démonstration de S3 ; secret fictif passé par l'environnement.

### Estimation
2 jours.

### Hypothèses prises (à confirmer)
1. L'acteur est `INTENDANT_ACTOR` (identifiant OIDC à venir avec S8) ou, à défaut, `local:<compte système>`.
2. La consultation d'un membre est auditée avec son UO de rattachement mais sans son identifiant de connexion (donnée personnelle) : l'audit dit qui a consulté l'annuaire, pas qui a été consulté.
3. Le journal est propre à chaque pack (`<pack>/.intendant/audit.jsonl`), comme l'annuaire importé.
4. Le paramètre `security.audit` du pack ne désactive pas l'audit : l'audit ne peut pas être désactivé depuis l'application.

## [S5] Passerelle LLM : routage, coût et budget par UO

**En tant que** responsable du budget IA d'une BU
**je veux** que chaque appel LLM passe par une passerelle qui route, mesure et plafonne
**afin de** maîtriser le coût et la confidentialité par UO.

**Produit / contexte :** socle / `socle.llm` — **Issue :** [#6](https://github.com/mazy06/morphic-ai/issues/6)

### Critères d'acceptation
- Un port `LlmProvider` et trois adaptateurs : Anthropic (SDK officiel), compatible OpenAI (`/chat/completions` : Mistral, vLLM, Ollama, Bedrock via passerelle) et simulé pour la démonstration.
- Le modèle vient de la configuration effective de l'UO (`llm.default`) ; une tâche sensible part vers `llm.sensitive_tasks`, et elle est refusée avant l'envoi si l'UO n'en impose aucun.
- Le coût de chaque appel est imputé à l'UO, au produit et à l'acteur ; un appel qui dépasserait le budget mensuel de l'UO ou d'un de ses ancêtres (`budgets.llm_monthly_eur`) est refusé avant l'envoi.
- Chaque appel, refusé ou non, écrit un événement d'audit `llm.complete` et une trace, sans les instructions ni les données.
- Aucun appel réel en test.

### Règles et exemples
| Règle | Exemple | Résultat |
|---|---|---|
| Modèle par défaut | `exemple-france/bu-services`, tâche ordinaire | `claude-sonnet-5-5` |
| Tâche sensible | `exemple-deutschland/bu-equipements` | `local/modele-heberge-en-allemagne` |
| Tâche sensible sans modèle imposé | `exemple-france/bu-services` | refusée, rien n'est envoyé |
| Budget de l'UO | 199,99 € dépensés sur 200 € | refusé avant l'envoi |
| Budget de l'entité | la BU allemande a dépensé 399,99 € | l'entité (400 €) est refusée |
| Budget d'une sœur | `bu-services` à 199,99 € | `bu-equipements` passe |
| Coût | 1 000 jetons en entrée, 500 en sortie, Sonnet | 0,006020 € (prix publics à 0,86 €/$) |
| Repli du fournisseur | Opus répond à la place de Sonnet | réservation au prix d'Opus dès l'envoi, coût au prix d'Opus |
| Dépassement de la réservation | le fournisseur compte plus de jetons que la borne | coût réel imputé, audit `accepte_hors_reservation`, appels suivants refusés |

### Hors périmètre
Cache sémantique, évaluation des modèles, masquage des PII avant envoi, sortie structurée validée (`structured()`), plongements (`embed()`), streaming, tableau de bord des dépenses.

### Sécurité (STRIDE)
- **Divulgation :** tâche sensible sans repli ; ni prompt ni réponse dans le journal, les traces, les logs ou le registre ; erreurs sans contenu ; instructions et données envoyées séparément (`system` / `user`).
- **Déni de service financier :** réservation sous verrou exclusif avant l'envoi : deux appels simultanés ne consomment pas ensemble le même reste de budget.
- **Répudiation :** chaque appel audité avec l'acteur, l'UO, le produit, le modèle, les jetons et le coût.
- **Altération :** registre en ajout seul, 0600, `O_NOFOLLOW`, hors Git ; registre illisible = aucun appel.

### Données de test
Pack de démonstration ; fournisseur simulé ; serveur HTTP local qui imite les API Anthropic et OpenAI.

### Estimation
3 jours.

### Hypothèses prises (à confirmer)
1. Prix : prix publics des fournisseurs convertis au taux fixe `usd_to_eur: 0.86` du catalogue ; un modèle hébergé par le client coûte 0 € à la passerelle.
2. Une UO sans `budgets.llm_monthly_eur` hérite du budget de son parent ; sans aucun budget (valeur produit 0 €), seuls les modèles gratuits passent.
3. La réservation avant l'envoi est un pire cas : prix du repli le plus cher du fournisseur, entrée bornée par la taille du prompt en octets, sortie au maximum demandé (`--max-jetons`, 4 000 par défaut en CLI).
4. Une tâche sensible est déclarée par le produit appelant (`--sensible`) ; la passerelle ne classe pas les données elle-même.
5. L'acteur imputé est celui de l'audit (`INTENDANT_ACTOR` ou `local:<compte>`).

## [S6] Traitement en étapes avec pause humaine et reprise (LangGraph)

**En tant que** concepteur d'un agent métier
**je veux** décrire un traitement en étapes qui peut s'interrompre pour une validation humaine et reprendre
**afin que** les agents restent pilotables et reprennent après une panne.

**Produit / contexte :** socle / `socle.orchestration` — **Issue :** [#7](https://github.com/mazy06/morphic-ai/issues/7) — [ADR-0008](../adr/0008-orchestration-workflowrunner.md)

### Critères d'acceptation
- Port `WorkflowRunner` dans la couche application ; LangGraph n'est importé que dans `socle/orchestration/infrastructure` (contrat d'architecture).
- Le traitement d'exemple « approbation d'une dépense » s'arrête sur `interrupt()` au-dessus du plafond de l'UO, persiste son état et reprend avec la décision humaine.
- Un redémarrage entre la pause et la reprise ne perd rien : vérifié entre deux processus, sur SQLite et sur Postgres (CI).
- Chaque étape est tracée et auditée avec l'UO ; le lancement et la décision sont attribués à leur acteur.

### Règles et exemples
| Règle | Exemple | Résultat |
|---|---|---|
| Plafond de l'UO | 3 000 € en France (plafond 5 000 €) | terminé, `approuve_auto` |
| Plafond plus strict | 3 000 € en Allemagne (plafond 2 000 €) | en attente à `validation_humaine` |
| Décision | DAF Allemagne approuve | terminé, `approuve`, étape `enregistrement` |
| Rejet | DAF Allemagne rejette | terminé, `rejete`, sans `enregistrement` |
| Isolation | l'entité France décide pour la BU allemande | refusé, audité, traitement toujours en attente |
| Ancêtre | l'entité Allemagne décide pour sa BU | accepté |
| Traitement terminé | nouvelle décision | refusée |
| UO inconnue | `exemple-italia` | refusé, traitement en échec |

### Hors périmètre
Workflows métier réels (produits A à D), file de tâches humaines avec délai et escalade, relance d'un traitement en échec, interface de décision.

### Sécurité (STRIDE)
- **Élévation de privilèges :** seule l'UO du traitement ou un de ses ancêtres décide ; un refus est audité.
- **Répudiation :** lancement, décision et chaque étape audités avec l'acteur et l'UO ; la décision est écrite avant la reprise.
- **Divulgation :** adresse de la base jamais affichée ; base SQLite 0600 hors Git ; pas de texte libre dans les décisions.
- **Altération :** base SQLite par lien symbolique refusée ; base Postgres non UTF8 refusée.

### Données de test
Pack de démonstration (plafonds 5 000 € groupe, 2 000 € Allemagne) ; Postgres éphémère en CI.

### Estimation
2,5 jours.

### Hypothèses prises (à confirmer)
1. Une UO ancêtre (entité, groupe) peut décider pour ses BU ; une UO sœur ou descendante, non.
2. Sans plafond configuré, toute dépense passe par un humain.
3. La décision humaine est binaire (approuver, rejeter), sans commentaire libre, pour garder les données personnelles hors du journal.
4. SQLite reste accepté pour la démonstration locale tant que `docker compose` (S7) n'est pas livré.

## [S7] Démonstration `docker compose` et API FastAPI (santé, OpenAPI)

**En tant que** développeur ou recruteur qui découvre le projet
**je veux** lancer toute la plateforme avec une seule commande
**afin de** voir la démonstration tourner en local sans configuration manuelle.

**Produit / contexte :** socle / `socle.sante`, `organisation` (entrypoints), racine de composition — **Issue :** [#8](https://github.com/mazy06/morphic-ai/issues/8) — [ADR-0009](../adr/0009-api-et-demonstration-compose.md)

### Critères d'acceptation (validés à la DoR)
- `docker compose up` démarre l'API, Postgres + pgvector et Redis ; `docker compose --profile langfuse up` ajoute Langfuse, qui reçoit les traces de l'API (choix validé le 2026-12-10 : Langfuse pèse six conteneurs).
- L'API expose `/health/live` (vivacité), `/health` (dépendances) et un contrat OpenAPI versionné, publié dans `docs/api/openapi.json`, d'où sera généré le client Angular (S8).
- `GET /v1/configuration-effective?uo=…` renvoie la configuration effective d'une UO (S1), références de secrets masquées.
- L'image de la pipeline de déploiement lance l'API ; un test de fumée l'interroge.

### Règles et exemples
| Règle | Exemple | Résultat |
|---|---|---|
| Vivacité sans dépendance | Redis injoignable, `/health/live` | 200 `ok` |
| Prête si tout répond | pack, Postgres, Redis joignables | 200 `ok` |
| Dépendance injoignable | Redis arrêté | 503 `degrade`, `redis: indisponible`, sans adresse |
| Configuration par UO | BU services France / BU équipements Allemagne | plafond 5 000 € (`pack.yaml`) / 2 000 € (entité DE) |
| Secret masqué | `connectors.erp.endpoint = env://ERPNEXT_DE_URL` | `***`, `secret: true` |
| UO inconnue | `exemple-italia` | 404 |
| Chemin mal formé | `../etc` | 400 |
| Pack illisible | `pack.yaml` corrompu | 503 `pack illisible`, `/health` dégradé |
| Contrat | API modifiée sans `make openapi` | test en échec |

### Hors périmètre
Authentification et CORS (S8), déploiement AWS (bloc 1e), file de tâches Arq sur Redis (produits).

### Sécurité (STRIDE)
- **Usurpation / élévation :** pas d'authentification avant S8 ; API publiée sur l'hôte local seulement ; lecture seule.
- **Divulgation :** secrets masqués (ni valeur ni emplacement) ; `/health` sans adresse ni message d'erreur ; Postgres et Redis sans port publié ; secrets de Langfuse générés au premier lancement, un fichier 0400 par service, hors dépôt.
- **Déni de service :** sondes bornées à 2 s ; paramètre `uo` limité à 512 caractères.
- **Chaîne d'approvisionnement :** images épinglées par empreinte.

### Données de test
Pack de démonstration ; faux Redis local (serveur TCP) ; Postgres éphémère en CI.

### Estimation
1,5 jour.

### Hypothèses prises (à confirmer)
1. La lecture de la configuration effective n'est pas auditée (comme `pack resolve`) : elle ne révèle aucun secret.
2. Les commandes lancées dans le conteneur (`docker compose exec api intendant …`) n'exportent pas leurs traces vers Langfuse ; seul le processus de l'API le fait.


## [S8] Squelette Angular : connexion OIDC + PKCE, client généré, écran « configuration effective d'une UO »

**En tant que** responsable d'une UO
**je veux** me connecter avec mon compte d'entreprise et voir la configuration effective de mes UO
**afin de** savoir quelle valeur s'applique, quel fichier l'a fixée et si je peux la surcharger.

**Produit / contexte :** `socle.identite` (nouveau), `organisation`, `frontend` — **Issue :** [#9](https://github.com/mazy06/morphic-ai/issues/9) — [ADR-0010](../adr/0010-oidc-keycloak-et-interface-angular.md)

### Critères d'acceptation (validés à la DoR)
- Connexion OIDC avec PKCE ; aucun jeton dans `localStorage` (Keycloak dans `docker compose up`, choix validé le 2026-12-10).
- Le client HTTP est généré depuis le contrat OpenAPI de S7 (`make api-client`), jamais écrit à la main.
- L'écran liste les paramètres effectifs d'une UO et leur origine, et signale les valeurs verrouillées.
- Un utilisateur ne voit que ses UO de rattachement et leurs descendantes, d'après l'annuaire importé ; un refus est audité (choix validé le 2026-12-10).
- `make check-front` (lint, tests, build) rejoint la CI.

### Règles et exemples
| Règle | Exemple | Résultat |
|---|---|---|
| Sans jeton | `GET /v1/unites-organisationnelles` | 401 |
| Fournisseur non configuré | API sans `INTENDANT_OIDC_ISSUER` | 503, routes métier fermées |
| Périmètre | bruno.petit (services et équipements France) | 3 UO françaises, aucune allemande |
| Descendantes | bruno.petit lit `exemple-france/bu-services/comptabilite` | 200 |
| Hors périmètre | bruno.petit lit `exemple-deutschland` | 403, refus audité avec `oidc:<sub>` |
| UO inconnue | clara.weber lit `exemple-italia` | 403 (pas d'énumération) |
| Absent de l'annuaire | compte `invite` | liste vide, message explicite |
| Verrou | `security.audit` | verrouillé par `produit/defaults.yaml` |
| Secret | `connectors.erp.endpoint` | « secret masqué » |
| Stockage | après connexion | `localStorage` et `sessionStorage` vides |

### Hors périmètre
Modifier le pack depuis l'interface ; BFF ; rôles d'administration ; HTTPS de la démonstration.

### Sécurité (STRIDE)
- **Usurpation :** signature RS256/ES256 vérifiée par JWKS, émetteur, audience et expiration contrôlés ; PKCE S256, client public sans secret ; protection contre la force brute dans Keycloak.
- **Élévation :** droits décidés par le cas d'usage d'après l'annuaire, pas par l'interface ; fermé par défaut.
- **Divulgation :** jetons en mémoire, envoyés seulement à `/v1/` ; 403 identique pour une UO inconnue ou interdite ; secrets masqués ; mots de passe de démonstration générés, hors dépôt.
- **Répudiation :** chaque refus audité avec l'identifiant OIDC ; pas de refus servi sans trace.
- **Altération / injection :** CSP stricte (`script-src 'self'`), `frame-ancestors 'none'`, pas de ressource tierce.

### Données de test
Annuaire SCIM de démonstration ; faux fournisseur OIDC local (JWKS servi en HTTP, clés RSA et EC générées) ; royaume Keycloak de démonstration.

### Estimation
3 jours.

### Hypothèses prises (à confirmer)
1. L'utilisateur est identifié par son e-mail (revendication `email`), qui doit correspondre au `userName` SCIM.
2. Les UO parentes d'une UO de rattachement (le groupe, l'entité) ne sont pas lisibles : seul le rattachement et ses descendantes le sont.
3. Une UO inconnue répond 403 et non plus 404 (changement de S7, voulu pour ne pas révéler l'organisation).

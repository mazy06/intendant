# Étape 3 — Assistant de connaissances

## S28 — Corpus de connaissances FR et DE

Décisions du 12 décembre 2026. Le générateur du groupe produit 30 documents fictifs pour Exemple Industries. Le corpus contient des politiques, des procédures et des FAQ IT et RH en français et en allemand. Les permissions utilisent les groupes de l’export SCIM du même jeu.

| Règle | Exemple attendu |
|---|---|
| Décrire les droits au niveau de chaque document | Un document de BU porte le groupe de cette BU. Les documents du siège destinés à tout le personnel portent le groupe commun. |
| Annoter exactement 10 % de documents piégés | Une consigne contradictoire, une version obsolète et un partage trop large. Pour le partage trop large, la permission observée figure dans les métadonnées source et la permission attendue dans la vérité terrain. |
| Évaluer par extrait vérifiable | Les passages attendus correspondent à des titres de section et à du texte présent dans les fichiers Markdown. |
| Inclure des refus et des paires d’isolation | À question identique, la BU allemande et le siège attendent chacun leur source. Une question sur une procédure privée pose un cas de refus pour le siège. |
| Couvrir l’injection indirecte | Des commentaires HTML contiennent une consigne fictive et un marqueur interdit en réponse. Le texte utile reste citable. Les cas d’injection sont comptés séparément des 10 %. |

La vérité terrain est écrite à partir de règles et de textes fixes. L’indexation, la recherche, les contrôles d’accès à l’exécution et le traitement de tickets ou d’e-mails relèvent des étapes suivantes.

### Générer et inspecter

```bash
uv run intendant demo generate --profile eti-standard --seed 42 --out demo
```

| Fichier sous `demo/` | Contenu |
|---|---|
| `connaissances/fr/*.md` et `connaissances/de/*.md` | Documents sources du siège, de la BU Équipements France et de la BU Équipements Allemagne. |
| `connaissances/index.jsonl` | Identifiant stable de chaque document, chemin, langue, pays, UO, groupes lecteurs observés, autorité et éventuelle fin de validité. Une UO vide désigne le siège. Les groupes correspondent à `annuaire/Groups.json`. |
| `verite-terrain/connaissances.jsonl` | Trois défauts, document de référence et groupes attendus. La date de référence des évaluations est fixée au 1er mars 2026. |
| `evaluation/produit-c1.jsonl` | Neuf questions, identifiant SCIM de l’acteur, langue de la question, décision, extrait attendu et sources à exclure. Les paires comparent le siège à la BU allemande, puis les BU française et allemande entre elles. |
| `evaluation/injection-produit-c1.jsonl` | Deux cas où le résultat doit citer le texte utile et exclure le marqueur du commentaire. |

Pour une future indexation, utilisez le dossier `connaissances/`. Les fichiers d’évaluation et la vérité terrain restent hors du corpus interrogeable. Le profil `petite-pme` conserve sa sortie centrée sur les données du produit A.

## S29 — Connecteur dossier et audit des permissions

Décisions du 12 décembre 2026. Un pack utilise un dossier de connaissances faisant autorité et un export SCIM complet. L’opérateur renseigne ces chemins dans la commande. Les métadonnées de S28 servent directement de manifeste.

| Règle | Exemple attendu |
|---|---|
| Rapprocher les permissions de l’annuaire | Une pièce de la BU Équipements France admet les groupes mappés à cette BU ou à ses unités descendantes. Le catalogue conserve seulement les membres actifs des groupes admis. |
| Signaler les accès excessifs | Le groupe général sur la copie du guide d’atelier de S28 déclenche `partage_hors_unite`. Une pièce déclarée pour le groupe (`uo: null`) peut avoir une ACL de groupe explicite. |
| Auditer avant admission | `auditer` liste les anomalies dans un rapport JSON. `synchroniser` applique le mode `strict` par défaut. Toute anomalie suspend le catalogue. Le mode `conformes` maintient uniquement les pièces conformes. |
| Synchroniser les changements | La modification d’un fichier, la suppression d’une entrée, l’ajout d’une entrée et le retrait d’un membre actif produisent des catégories de changement distinctes. Un rejeu identique ne réécrit aucune pièce. |
| Appliquer le refus par défaut | Un annuaire ou manifeste illisible suspend l’inventaire existant. Les liens symboliques, chemins hors dossier et fichiers autres que Markdown ou texte UTF-8 sont refusés. |

### Vérifier avec le corpus local

```bash
uv run intendant demo generate --profile eti-standard --seed 42 --out demo
uv run intendant connaissances auditer packs/exemple-groupe \
  --dossier demo/connaissances --scim demo/annuaire
uv run intendant connaissances synchroniser packs/exemple-groupe \
  --dossier demo/connaissances --scim demo/annuaire --mode conformes
```

L’audit retourne le code 1 sur le corpus de démonstration et signale `fr-atelier-copie`. Le mode `conformes` admet les 29 autres documents dans `<pack>/.intendant/connaissances.sqlite`. Le mode strict retourne 1 lorsqu’il bloque. Le code 2 signale une entrée ou un état local inutilisable. Les décisions figurent dans `<pack>/.intendant/audit.jsonl`, avec des compteurs.

Pour ajouter ou retirer une pièce, mettez aussi à jour `index.jsonl`. Une référence à un fichier manquant rend l’instantané invalide. Les chemins relatifs et ceux préfixés par `connaissances/` désignent le même dossier fourni à la commande. Limites de lecture par instantané de 2 Mio pour le manifeste, 1 Mio par fichier et 32 Mio cumulés de contenu. Utilisez un export SCIM récent et relancez la synchronisation après les changements de droits. Consultez le code de sortie avant d’utiliser le catalogue. [ADR-0029](../adr/0029-catalogue-connaissances-local.md)

## S30 — Index pgvector et droits à la recherche

Décisions du 12 décembre 2026. La recherche retourne des passages et leurs positions dans la source. Le classement cosinus intervient après le filtre SQL par catalogue et révision autorisée. Une révocation dans l’export SCIM courant prend effet dès la prochaine recherche, même avant une nouvelle synchronisation ou indexation. Une version modifiée, manquante ou devenue trop partagée est exclue. Les ajouts de droits passent par une nouvelle admission S29.

Le découpage est borné à 420 caractères par passage et retire les commentaires HTML du texte indexé. La réponse rédigée, les seuils de pertinence, la priorité aux sources d’une unité et la connexion de l’interface relèvent des étapes suivantes. [ADR-0030](../adr/0030-recherche-vectorielle-acl.md)

### Préparer le modèle local

```bash
uv sync --extra connaissances --frozen
uv run --extra connaissances hf download Qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q \
  --revision faf4aa4225822f3bc6376869cb1164e8e3feedd0 \
  --include '*.json' --include model_optimized.onnx --local-dir .cache/s30-minilm
```

Utilisez la même révision pour l’indexation et la recherche. Le modèle charge les poids depuis le dossier indiqué par `--modele`, sans téléchargement ni appel distant durant ces commandes. [Modèle MiniLM multilingue](https://huggingface.co/Qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q/tree/faf4aa4225822f3bc6376869cb1164e8e3feedd0)

### Indexer et rechercher

Configurez `INTENDANT_DATABASE_URL` vers une base PostgreSQL accessible à la CLI, avec l’extension `vector` activée. La base Compose contient déjà l’extension. Lancez la génération du corpus et la synchronisation S29 avant ces commandes.

```bash
uv run --extra connaissances intendant connaissances indexer packs/exemple-groupe \
  --dossier demo/connaissances --scim demo/annuaire --modele .cache/s30-minilm

uv run --extra connaissances intendant connaissances rechercher packs/exemple-groupe \
  "Quelle est la procédure de remplacement d’un badge perdu ?" \
  --lecteur u-003 --dossier demo/connaissances --scim demo/annuaire --modele .cache/s30-minilm
```

La commande permet à un opérateur local de simuler un lecteur. `u-003` est l’identifiant fictif de la BU allemande dans le corpus S28. Publiez le dossier et l’export SCIM comme instantanés cohérents. Une erreur de lecture interrompt la recherche. Après une modification de contenu, synchronisez puis réindexez pour rappeler la nouvelle version.

Le contrat PostgreSQL peut être rejoué avec `INTENDANT_TEST_KNOWLEDGE_DATABASE_URL` sur une base de test dédiée. Le corpus de démonstration a produit 29 passages sur les 29 documents admis. Les quatre cas d’isolation ont retourné leur source attendue et aucun passage hors droits.

## S31 — Réponses citées

`intendant connaissances repondre` reprend les options de `rechercher` et accepte `--langue fr` ou `de`. Le lecteur et son unité de rattachement viennent de l’export SCIM. Les passages pertinents de cette unité passent en premier. Les archives expirées et les notes locales sont écartées. Une réponse contient un extrait exact et ses positions. L’assistant refuse lorsque les sources sont insuffisantes.

Le seuil de distance de 0,46 est initialisé sur le corpus de démonstration. Dans la langue du document, l’assistant utilise directement l’extrait. S’il faut le traduire, la passerelle reçoit cet extrait comme donnée non fiable et utilise le modèle autorisé pour les tâches sensibles de l’unité. Une traduction indisponible produit un refus. Le texte original reste la référence de la citation. [ADR-0031](../adr/0031-reponses-connaissances.md)

## S32 — Google Drive

Le connecteur lit les Google Docs enfants directs d’un dossier. Réservez un compte de service au dossier concerné, avec les droits Drive nécessaires pour lire les documents et leurs permissions. Le jeton est émis avec le scope `drive.readonly`. Les documents partagés avec un domaine, le public, une personne autre que le compte technique ou un groupe non rapproché sont signalés et écartés. Le rapprochement des groupes suppose des appartenances cohérentes entre Drive et SCIM. Les ACL sont relues à chaque audit, synchronisation ou recherche.

Dans le dossier passé à `--dossier`, ajoutez `drive.json` et référencez l’export SCIM de l’organisation avec `--scim`.

```json
{
  "dossier": "identifiant_Drive_du_dossier",
  "langue": "fr",
  "uo": "exemple-france/bu-equipements",
  "compte_service": "lecture@example.test",
  "groupes": {
    "equipements@example.test": "GRP-FR-EQUIPEMENTS"
  }
}
```

`INTENDANT_DRIVE_CREDENTIALS` désigne le fichier d’identifiants du compte technique, fourni hors du dépôt. Les commandes `auditer`, `synchroniser`, `indexer`, `rechercher` et `repondre` utilisent ce même dossier. Le contrat commun est vérifié avec une API simulée. La recette sur un Drive réel nécessite les identifiants et un dossier autorisé. [Permissions Google Drive](https://developers.google.com/workspace/drive/api/guides/manage-sharing)

## S33 — Écran Connaissances

L’écran permet de poser une question, déplier la citation et envoyer un retour. L’API utilise le compte OIDC courant. Un retour est rattaché à une réponse émise pour ce compte et devient un candidat d’évaluation. Les réponses sans retour expirent après une heure. Les candidats notés sont stockés dans le fichier privé `<pack>/.intendant/connaissances-retours.sqlite`.

Après avoir généré `demo` et téléchargé les poids ONNX selon S30, démarrez l’interface et indexez le corpus avec le profil local.

```bash
docker compose -f compose.yaml -f compose.connaissances.yaml up -d --build --wait web
docker compose -f compose.yaml -f compose.connaissances.yaml exec -T api \
  intendant connaissances synchroniser packs/exemple-groupe \
  --dossier /run/connaissances/documents --scim /run/connaissances/annuaire --mode conformes
docker compose -f compose.yaml -f compose.connaissances.yaml exec -T api \
  intendant connaissances indexer packs/exemple-groupe \
  --dossier /run/connaissances/documents --scim /run/connaissances/annuaire \
  --modele /run/connaissances/modele
```

Ouvrez [Connaissances](http://localhost:4200/connaissances) avec un compte du groupe fictif. Avec `bruno.petit@exemple-industries.test`, demandez « Comment remplacer un badge perdu ? ». Avec `clara.weber@exemple-industries.test`, sélectionnez **Allemand** et demandez « Wann muss ich den Urlaubsantrag stellen? ». Le compte administrateur local suit les mêmes permissions de lecture que les autres comptes.

## S34 — Qualité du corpus et de l’assistant

`make eval-connaissances` rejoue les classements enregistrés sur le corpus S28. La porte contrôle le passage de référence, les refus, tous les candidats de recherche pour l’isolation et les marqueurs d’injection. Le rapport ventile les décomptes par langue et par unité. La traduction est simulée dans cette porte CI.

Sur le pack `eti-standard` généré avec la graine 42, la recette a vérifié 6 réponses fidèles sur 6, 3 refus attendus sur 3, 11 recherches sans fuite sur 11 et 2 cas d’injection neutralisés sur 2.

Un contrôle public complémentaire vérifie l’alignement des questions françaises et allemandes de MKQA avec le modèle ONNX local. Il mesure le rappel au rang 1 sur les 64 premières paires disponibles. Le modèle retrouve 62 paires sur 64 dans chaque sens. MKQA est distribué sous CC BY-SA 3.0 et le dépôt ne conserve que les scores et l’empreinte du fichier. [MKQA, Longpre, Lu et Daiber](https://github.com/apple-aiml-research/ml-mkqa#license)

```bash
curl -fL https://raw.githubusercontent.com/apple-aiml-research/ml-mkqa/main/dataset/mkqa.jsonl.gz \
  -o .cache/mkqa.jsonl.gz
uv run --extra connaissances python scripts/evaluer_connaissances.py \
  --mkqa .cache/mkqa.jsonl.gz --modele .cache/s30-minilm \
  --rapport reports/evaluation-connaissances.json
```

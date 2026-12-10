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
- `morphic pack validate <pack>` sort en code 0 si le pack est valide, en code 1 avec la liste des erreurs sinon.
- `morphic pack resolve <pack> --ou exemple-france/bu-services` affiche la configuration effective et l'origine de chaque valeur.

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

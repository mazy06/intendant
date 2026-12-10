# Definition of Ready (DoR)

Une story est prête quand quelqu'un qui ne l'a pas écrite peut la développer sans revenir poser des questions bloquantes.

## Modèle de user story

```markdown
## [A-12] Détecter les factures en double

**En tant que** comptable fournisseurs de la BU Équipements France
**je veux** que les factures en double soient signalées avant validation
**afin de** ne jamais payer deux fois la même facture.

**Produit / contexte :** A. Documents / `documents`
**UO concernées :** toutes ; règles identiques au niveau groupe, non surchargeables (sécurité)

### Critères d'acceptation (exemples, rédigés en Gherkin dans les tests)
- Une facture identique (même fournisseur, même numéro, même montant) à une facture déjà reçue est marquée « doublon probable » et envoyée en validation humaine.
- Deux factures du même numéro chez deux fournisseurs différents ne sont pas des doublons.
- Une facture d'une autre BU n'est jamais comparée (cloisonnement).

### Règles et exemples (example mapping)
| Règle | Exemple | Résultat |
|---|---|---|
| Même fournisseur + numéro + montant | F-2026-001, 1 200,00 € reçue deux fois | Doublon |
| Numéro normalisé (espaces, casse, tirets) | « f 2026 001 » et « F-2026-001 » | Doublon |

### Hors périmètre
Quasi-doublons avec montant différent (story A-13).

### Sécurité (STRIDE pertinent)
Divulgation : la recherche de doublons est filtrée par UO.

### Données de test
Générateur de démonstration, profil `eti-standard` : 3 % de doublons injectés.

### Mesure
Doublons détectés sur le jeu de test : 100 % (hypothèse).

### Estimation
2 jours.
```

## Checklist

### Valeur et compréhension
- [ ] La story suit le format « En tant que… je veux… afin de… » avec un persona réel de la fiche produit.
- [ ] La valeur métier est explicite et reliée à un indicateur de la fiche produit.
- [ ] Le hors périmètre est écrit.

### Critères d'acceptation
- [ ] Au moins un critère par comportement attendu, formulé comme exemple vérifiable.
- [ ] Les cas limites et cas d'erreur sont listés (entrée vide, format invalide, système externe indisponible).
- [ ] Une séance d'example mapping (règles → exemples → questions) a eu lieu ou les exemples sont dans la story.
- [ ] Aucune question ouverte bloquante ne reste.

### Architecture
- [ ] Le produit et le contexte métier sont identifiés.
- [ ] Les dépendances entre contextes passent par une API publique existante, sinon un ADR est prévu.
- [ ] Les ports et adaptateurs nécessaires sont identifiés (nouveau connecteur ? nouveau port ?).

### Multi-BU et configuration
- [ ] L'impact sur les unités organisationnelles est décrit : règle groupe, surchargeable par BU, ou verrouillée.
- [ ] Les nouveaux paramètres de configuration sont listés, avec leur valeur par défaut et la règle de fusion (le plus bas l'emporte, ou le plus restrictif pour la sécurité).

### Sécurité et conformité
- [ ] Les données manipulées sont identifiées et classées (personnelles, confidentielles).
- [ ] Les menaces STRIDE pertinentes sont notées avec le contrôle attendu.
- [ ] Si la story ajoute une écriture vers un système externe : politique d'action définie (jamais, validation humaine, automatique sous plafond).
- [ ] Si un contenu externe est lu par un LLM : le risque d'injection est couvert par un test.

### Données, LLM et mesure
- [ ] Les données de test existent (générateur, jeu public) ou leur création fait partie de la story.
- [ ] Si un comportement LLM change : le jeu d'évaluation concerné est identifié.
- [ ] Les hypothèses de mesure (qualité, coût, latence) sont notées.

### Taille
- [ ] Estimée à 3 jours ou moins ; sinon découpée verticalement.
- [ ] Indépendante des autres stories en cours, ou la dépendance est explicite.

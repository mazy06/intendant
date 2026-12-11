<!--
Le contrôle « Definition of Done » bloque la PR tant que :
- aucune user story n'est liée (Closes #<numéro>) ;
- un point n'est ni coché ni déclaré non applicable avec une raison :
  - [ ] <point> — N/A : <raison>
Ne supprime pas de ligne : une ligne absente compte comme un manque.
-->
## Objectif

Closes #

## Décisions prises

## Contrôles
`make check` : <résultat chiffré : tests, couverture, contrats>

## Points non vérifiés

## Definition of Done

### Fonctionnel
- [ ] Chaque critère d'acceptation est couvert par un scénario BDD qui passe
- [ ] Le comportement est démontré sur le pack de démonstration (au moins deux UO si la story touche au multi-BU)

### Tests
- [ ] Le code de production a été écrit pour faire passer un test qui échouait (TDD)
- [ ] Domaine testé sans entrée-sortie, couche application testée avec des faux adaptateurs
- [ ] Chaque port a un adaptateur dans infrastructure, câblé dans bootstrap, qui passe la suite de contrat
- [ ] Chaque bug corrigé a un test de non-régression
- [ ] Les cas limites sont testés ou consignés en dette (donnée manquante, rejeu, concurrence, autre UO, bornes, échec externe)
- [ ] Couverture du nouveau code d'au moins 80 % (90 % pour le domaine), branches comprises

### Qualité et architecture
- [ ] make check passe (ruff, mypy strict, contrats d'architecture, tests, couverture, pip-audit)
- [ ] Aucun noqa, type: ignore ou règle désactivée sans justification écrite
- [ ] Complexité cyclomatique d'au plus 10 par fonction ; complexité des algorithmes non triviaux documentée
- [ ] Toute décision structurante a son ADR dans docs/adr

### Sécurité et conformité
- [ ] Tests de sécurité pertinents au vert (isolation entre UO, injection de prompt, écritures non autorisées)
- [ ] Aucun secret ni donnée personnelle réelle dans le code, les tests ou les logs
- [ ] Les actions sensibles émettent un événement d'audit
- [ ] Les appels LLM des tests sont simulés ou rejoués ; évaluation lancée si un prompt ou un modèle change

### Configuration, observabilité, documentation
- [ ] Nouveaux paramètres déclarés dans le schéma du pack, avec valeur par défaut et règle de fusion testée
- [ ] Le pack de démonstration est à jour et intendant pack validate passe
- [ ] Nouveaux flux tracés (OpenTelemetry) avec l'UO et le produit en attributs
- [ ] README, fiche produit ou guide d'exploitation à jour si le comportement visible change

### Livraison
- [ ] Commits au format Conventional Commits
- [ ] CI au vert (Qualité)

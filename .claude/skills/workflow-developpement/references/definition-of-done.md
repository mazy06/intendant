# Definition of Done (DoD)

Une story est terminée quand elle est utilisable, prouvée et maintenable, pas seulement quand le code compile. Chaque point non satisfait est signalé explicitement avec sa raison.

## Fonctionnel
- [ ] Tous les critères d'acceptation sont couverts par des scénarios BDD qui passent.
- [ ] Le comportement est démontrable sur le groupe fictif (au moins deux UO quand la story touche au multi-BU).

## Tests (TDD)
- [ ] Le code de production a été écrit pour faire passer un test qui échouait.
- [ ] Tests unitaires du domaine sans entrée-sortie, rapides (la suite unitaire reste sous 30 s).
- [ ] Tests de la couche application avec des faux adaptateurs.
- [ ] Tout nouvel adaptateur passe la suite de tests de contrat de son port.
- [ ] Un bug corrigé est couvert par un test de non-régression.
- [ ] Les cas limites applicables sont testés ou consignés en dette : donnée manquante, rejeu, traitements simultanés, autre UO, bornes, échec du système externe (`tdd-bdd`).
- [ ] Chaque port a au moins un adaptateur dans `infrastructure/`, câblé dans `bootstrap/`, qui passe la suite de contrat.
- [ ] Couverture du nouveau code ≥ 80 % (≥ 90 % pour le domaine), couverture des branches activée.

## Qualité du code
- [ ] `ruff format` et `ruff check` : zéro erreur.
- [ ] `mypy --strict` : zéro erreur ; aucun `Any` non justifié.
- [ ] Complexité cyclomatique ≤ 10 et complexité cognitive ≤ 15 par fonction.
- [ ] Aucun `# noqa`, `# type: ignore` ou règle désactivée sans commentaire justifiant pourquoi.
- [ ] Les noms suivent le langage métier du glossaire (`architecture-ddd`).
- [ ] Pas de code mort, pas de code commenté, pas de `print`.

## Architecture
- [ ] `lint-imports` passe (couches hexagonales, domaine sans framework).
- [ ] Les tests d'architecture passent (contextes reliés uniquement par leur API publique).
- [ ] Toute décision structurante a son ADR dans `docs/adr/`.

## Complexité et performance
- [ ] La complexité en temps et en mémoire des algorithmes non triviaux est indiquée dans leur docstring.
- [ ] Aucune boucle imbriquée sur des collections non bornées sans justification ; pas de requêtes N+1.
- [ ] Les chemins critiques ont un test de performance (`pytest-benchmark`) sans régression.
- [ ] Le nombre d'appels LLM par unité métier (document, question, ticket) est borné et connu.

## Sécurité et conformité
- [ ] Les tests de sécurité pertinents passent : injection de prompt, isolation entre UO, SQL destructeur.
- [ ] Aucune écriture externe sans autorisation explicite de la configuration.
- [ ] Aucun secret, aucune donnée personnelle réelle dans le code, les tests ou les logs.
- [ ] Les erreurs remontées par un adaptateur ne recopient ni secret, ni message brut du système externe (qui peut contenir des données d'une autre UO ou des détails internes) : elles portent un code et un message métier, le détail va dans les logs filtrés.
- [ ] Les actions sensibles émettent un événement d'audit.
- [ ] `pip-audit` sans vulnérabilité critique nouvelle.

## SonarQube
- [ ] Quality gate au vert sur le nouveau code : 0 nouveau bug, 0 nouvelle vulnérabilité, 100 % des security hotspots revus, duplication ≤ 3 %, notes A en fiabilité, sécurité et maintenabilité.
- [ ] Si l'analyse n'a pas pu tourner localement, c'est indiqué et elle tourne en CI.

## LLM et évaluations
- [ ] Si un prompt, un modèle ou un comportement LLM change : évaluation lancée, scores ventilés par langue et par UO, aucune régression au-delà de la tolérance.
- [ ] Les appels LLM des tests sont simulés ou rejoués ; aucun appel réel dans les tests unitaires.

## Configuration et multi-BU
- [ ] Les nouveaux paramètres sont dans le JSON Schema du pack, documentés, avec valeur par défaut.
- [ ] La règle de fusion est testée (y compris « le plus restrictif l'emporte » si c'est un paramètre de sécurité).
- [ ] Le pack de démonstration est à jour et `cli pack validate` passe.

## Observabilité
- [ ] Les nouveaux flux sont tracés (OpenTelemetry), avec l'UO et le produit en attributs.
- [ ] Les logs sont structurés et sans donnée sensible.

## Documentation
- [ ] Fiche produit, README ou guide d'exploitation mis à jour si le comportement visible change.
- [ ] Docstrings sur les API publiques des contextes et sur les ports.

## Livraison
- [ ] Commit au format Conventional Commits.
- [ ] Pull request relue (auto-revue avec cette checklist si tu travailles seul).
- [ ] CI au vert.

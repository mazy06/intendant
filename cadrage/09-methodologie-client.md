# 09 — Méthodologie de déploiement chez un client

> C'est la partie qui distingue un Forward Deployed Engineer d'un développeur : la technique ne vaut que si elle est adoptée et produit un résultat mesuré chez le client.

## 1. Les 6 étapes (+ passation, section 7) (objectif : 10 jours ouvrés jusqu'au pilote)

| Étape | Durée | Activités | Livrable |
|---|---|---|---|
| **1. Découverte** | J1–J2 | Entretiens avec les utilisateurs et leurs managers ; observation du processus actuel (chronométré) ; inventaire des systèmes, des données et des contraintes de sécurité | Fiche de cadrage client |
| **2. Qualification** | J2 | Choix du produit et du périmètre ; vérification du besoin d'informer ou consulter le CSE ; tableau des responsabilités en cas d'erreur (RACI) ; indicateurs de succès chiffrés ; critères d'arrêt ; validation par le sponsor | Contrat de pilote d'une page |
| **3. Configuration** | J3–J5 | Écriture du pack ; connecteurs manquants ; jeu de référence construit avec les utilisateurs | Pack validé (`cli pack validate`) |
| **4. Évaluation** | J5–J6 | Évaluations, tests de sécurité, revue avec la sécurité du client | Rapport d'évaluation, fiche sécurité |
| **5. Pilote** | J7–J10+ | 5 à 20 utilisateurs ; point quotidien de 15 min ; corrections rapides | Journal du pilote |
| **6. Bilan et extension** | Fin de pilote | Mesure avant / après, retours, décision d'extension | Étude de cas ROI, plan de généralisation |

## 2. Fiche de cadrage client (modèle)
- Contexte et enjeu métier en une phrase.
- Sponsor, utilisateurs clés, référent IT, référent sécurité.
- Processus actuel : étapes, volumes, temps, erreurs, coût.
- Systèmes concernés et mode d'accès.
- Données : types, sensibilité, localisation, contraintes RGPD.
- Contraintes : hébergement, modèles autorisés, calendrier, budget.
- Indicateurs de succès et seuil d'acceptation.
- Risques et critères d'arrêt.

## 3. Mesure du ROI
- **Mesurer la situation de départ avant de déployer** (sinon aucune preuve possible).
- Gains : temps économisé × coût horaire chargé ; erreurs évitées × coût d'une erreur ; délais réduits (pénalités, remises pour paiement anticipé, satisfaction client).
- Coûts : LLM, infrastructure, temps de configuration, temps de validation humaine restant, maintenance.
- **Gain net, pas gain brut** : retrancher le temps de relecture, de correction et de supervision induit par l'IA. Mesurer ce temps pendant le pilote plutôt que l'estimer.
- Indicateur de déploiement : **temps jusqu'au premier prototype** sur les données du client, chronométré à chaque engagement pour vérifier que la capitalisation fait baisser l'effort.
- Présentation : un tableau, une phrase de conclusion, les hypothèses explicites.

### Coût total pour le client
Présenter le ROI **avec** le coût complet : consommation LLM, hébergement, temps de configuration et d'intégration, temps de validation humaine restant, maintenance et évolutions, formation. Un ROI sans coût total n'est pas crédible face à une direction financière.

## 4. Adoption et conduite du changement
- Impliquer les utilisateurs dans la construction du jeu de référence : ils deviennent co-auteurs.
- Présenter l'outil comme une aide qui retire le répétitif, pas comme un remplacement.
- Intégrer l'outil là où les gens travaillent déjà (ERP, Teams, ticketing) plutôt qu'ajouter une interface.
- Champions par équipe ; canal de retour simple ; corrections visibles en quelques jours.
- Suivre l'usage réel, pas seulement l'accès.

## 5. Gouvernance chez le client
- Comité de pilotage léger : sponsor, référent métier, IT, sécurité, toi.
- Rituels : point hebdomadaire de 30 min, rapport mensuel automatique.
- Processus de changement : toute modification de prompt ou de seuil passe par les évaluations et est tracée.

## 6. Groupes multi-BU : déployer par vagues
- **Avant la vague 1**, cartographier l'organisation : arbre des UO, systèmes par BU, pays et réglementations, sponsors locaux. Livrable : `org_units.yaml` et matrice « BU × système × pays ».
- Vague 1 dans une BU pilote motivée ; vague 2 dans les BU du même métier à l'étranger ; vague 3 dans d'autres métiers ; puis généralisation avec administration déléguée (détail dans [11-organisation-multi-bu.md](11-organisation-multi-bu.md)).
- Pour chaque nouvelle BU, l'étape 1 (découverte) se limite à ce qui diffère du pack existant : systèmes, langue, réglementation, processus.
- Un référent IA par BU, formé pendant la vague précédente, devient le relais local.
- Indicateur clé du déploiement : **temps d'activation d'une nouvelle BU**, à réduire de vague en vague.

## 7. Passation au client
Un FDE quitte le client un jour : l'équipe interne doit pouvoir exploiter et faire évoluer la solution.
- Formation des administrateurs et des référents de BU (configuration, évaluations, kill switch, runbooks).
- Documentation d'exploitation remise et revue ensemble.
- Tableau RACI final : qui surveille, qui modifie les seuils, qui répond d'une erreur, qui contacter.
- Période d'accompagnement définie, puis retrait progressif.
- Livrable : **dossier de passation** signé par le référent IT du client.

## 8. Retour vers le produit
- Chaque déploiement alimente une **liste de besoins récurrents**. Un besoin vu chez 2 clients ou plus devient candidat pour le socle ou un produit ; un besoin propre à un client reste dans son pack.
- Les connecteurs créés pour un client sont généralisés et ajoutés au registre.

## 9. Kit d'avant-vente
Ce qu'un FDE apporte avant la signature, pour que le client décide sur des faits. Préparé une fois, réutilisé à chaque prospect.

| Pièce | Contenu |
|---|---|
| Fiche de cadrage pré-remplie | Le modèle de la section 2, rempli sur le groupe fictif comme exemple |
| Estimation en jours | Grille par étape de la section 1 (découverte, configuration, intégration ERP, pilote, passation), avec les hypothèses et la liste des risques |
| Questionnaire de sécurité rempli | Réponses types aux questions habituelles d'un RSSI : hébergement et résidence des données, modèles utilisés, chiffrement, droits, journalisation, sous-traitants, réversibilité ; renvoie vers [02](02-securite-conformite.md) |
| Démo sur des données fournies | Procédure pour traiter en moins d'une journée un échantillon de documents du prospect, en lecture seule, et montrer les scores à côté du résultat |
| Proposition de pilote | Une page : périmètre, durée, mesure avant / après, conditions |


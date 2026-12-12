# Kit d’avant-vente Intendant

## Fiche de cadrage Exemple Industries

| Sujet | Hypothèse de travail |
|---|---|
| Sponsor et utilisateurs | Direction financière groupe. Comptables et référents de BU chargés de la revue. Équipe informatique responsable de l’identité et des connecteurs. |
| Premier flux | Factures reçues en français et en allemand. Documents PDF et électroniques. Préparation de brouillons avec contrôle des cas à risque. |
| Unités et systèmes | BU Services et Équipements en France, BU Équipements en Allemagne. Odoo en France, ERPNext en Allemagne, annuaire SCIM et connexion OIDC. |
| Données et droits | Factures fictives pour la démonstration. Pour un pilote, sélectionner les champs nécessaires et confirmer la résidence, les accès, la rétention et les modèles avec le RSSI. |
| Critères proposés | Mesurer le temps médian de revue, la justesse des champs critiques, le taux de revue et les coûts par unité. Fixer les seuils avec le sponsor après la mesure initiale. |
| Arrêt | Suspendre le pilote lors d’un défaut d’isolation, d’une écriture hors périmètre ou d’une erreur critique récurrente. |

## Estimation de la charge

| Étape | Jours de travail | Hypothèses et causes d’écart |
|---|---:|---|
| Découverte et diagnostic | 1–2 | Deux référents disponibles, inventaire des sources, échantillon représentatif. |
| Configuration du premier pack | 2–3 | Export SCIM disponible, rôles et règles de validation arbitrés. Les exceptions locales ajoutent des ateliers. |
| Intégration ERP | 2–4 | Sandbox et accès lecture disponibles, référentiels exploitables. Les champs ou modules spécifiques nécessitent une recette dédiée. |
| Pilote et bilan | 3–5 | Temps de travail réparti pendant le pilote. Relecture d’un échantillon de référence et revue des écarts. |
| Passation | 1–2 | Transfert à l’équipe client, procédure de reprise et responsable identifié. |
| Total indicatif | 9–16 | Charge de travail estimée. Le délai calendaire dépend des accès et de la disponibilité des équipes. |

## Centre de confiance et questionnaire RSSI

| Question | Réponse et preuve à examiner |
|---|---|
| Où les données sont-elles traitées ? | La démo locale reste sur son hôte. Le profil AWS S26 configure un point d’entrée à Paris et des profils d’inférence UE. La région d’un pilote se confirme dans le dossier d’hébergement. [ADR Bedrock](../adr/0028-bedrock-demo-eu.md) |
| Quels modèles et sous-traitants interviennent ? | Le modèle dépend de la politique de l’unité et de la tâche. Les appels réels du profil S26 passent par Amazon Bedrock. Documenter les sous-traitants et leurs conditions pour le périmètre retenu. [Passerelle LLM](../adr/0007-passerelle-llm.md) |
| Comment sont gérés chiffrement et secrets ? | HTTPS sur le profil cloud, références de secrets dans le pack, secrets d’infrastructure dans AWS Secrets Manager. Valider le chiffrement au repos, les clés et leur rotation dans la configuration du pilote. [Déploiement](../stories/1e-deploiement.md) |
| Qui peut lire ou écrire ? | Les accès s’appuient sur l’identité OIDC et le périmètre des unités issu de l’annuaire. L’intégration facture crée un brouillon sous réserve des règles de validation. [OIDC](../adr/0010-oidc-keycloak-et-interface-angular.md) · [Brouillons ERP](../adr/0022-brouillons-erp.md) |
| Comment enquêter ? | Le journal est chaîné par hash. Les décisions et appels sensibles sont auditables. La politique de conservation et l’export des journaux sont convenus avec le client. [Journal](../adr/0006-journal-d-audit-chaine.md) |
| Comment sortir du pilote ? | Restituer pack, résultats et exports convenus. Révoquer les comptes, retirer le connecteur de test et supprimer les copies selon la durée de conservation arrêtée. [Cadrage sécurité](../../cadrage/02-securite-conformite.md) |

## Diagnostic et démo sur échantillon

Remplir le diagnostic avec le référent métier avant de charger un fichier. Pour chaque lot, noter la BU, la langue, le format, la source, la qualité de lecture, la disponibilité d’une vérité terrain, la présence de données sensibles et le droit d’utiliser l’échantillon. Tester si l’annuaire permet d’isoler la BU, si les identifiants fournisseur rapprochent les systèmes et si des cas atypiques sont couverts. Reporter chaque point comme disponible, à préparer ou bloquant, avec un responsable.

Proposer une demi-journée après réception d’un échantillon approuvé et préparé.

1. Sélectionner des pièces représentatives et des cas de revue. Masquer les données inutiles. Conserver les originaux chez le prospect.
2. Préparer un pack et un stockage temporaires. Couper les écritures ERP et les appels distants tant que ces accès ne sont pas explicitement autorisés. Utiliser un connecteur ERP en lecture seule si un rapprochement est nécessaire.
3. Relever les fichiers, faire relire les champs critiques et consigner les décisions de revue. Afficher les résultats et les dénominateurs par langue et unité. Signaler les cas impossibles à évaluer avec la configuration retenue.
4. Remettre les scores, les types d’erreurs et les limites observées. Appliquer le calendrier de suppression convenu.

## Proposition de pilote

**Périmètre.** Une BU et un flux de factures entrantes. Élargissement à une seconde BU après recette des droits et des règles locales.

**Durée proposée.** Deux semaines, avec une mesure de référence avant traitement, puis une revue conjointe en fin de pilote.

**Mesure avant et après.** Chronométrer la saisie et la revue. Compter les corrections par champ critique et les cas acheminés en validation. Comparer les coûts en incluant la supervision et la relecture.

**Conditions de lancement.** Confirmer les rôles, la base de référence, l’environnement ERP de test, le canal de signalement et la conservation des données. Démarrer en lecture seule. Le client autorise séparément l’écriture de brouillons dans la sandbox.

**Livrables.** Pack documenté, bilan avant/après, relevé des incidents, revue des critères et décision conjointe de poursuite.

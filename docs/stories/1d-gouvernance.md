# Bloc 1d — Gouvernance

## S21 — Évaluation déterministe et porte de mise en production

[Issue #35](https://github.com/mazy06/intendant/issues/35) · [ADR-0025](../adr/0025-porte-evaluation-documents.md)

Un responsable de la plateforme exécute le corpus versionné du pack et obtient des scores global, par langue et par unité. La porte bloque la livraison quand un score passe sous le seuil, régresse au-delà de la marge ou ne couvre plus les groupes et nombres de vérifications de la référence.

| Cas BDD | Résultat |
| --- | --- |
| Corpus nominal avec une lecture électronique française, un refus de routage français et deux factures PDF allemandes | Les cinq groupes passent. Les preuves de l'extraction et le motif de refus sont évalués par le code produit. |
| Montant de référence perturbé au-delà de sa tolérance | Le rapport désigne le champ en échec, et le processus retourne 1. |
| Rejeu impossible, corpus ou référence invalide | Le processus retourne 2 et la CI bloque la livraison. |

Le corpus de démonstration évalue la lecture et l'extraction. Les traitements de validation et d'envoi ERP gardent leurs propres scénarios BDD. Le LLM juge et le rapport comparatif restent dans l'épopée de gouvernance.

## S22 — Suite de sécurité des documents

[Issue #36](https://github.com/mazy06/intendant/issues/36)

Le job Qualité exige la réussite de tous les cas S22 sur chaque pull request et avant le déploiement. Le résumé publie les résultats S22 avec les scores S21, y compris si une porte échoue. Il contient les compteurs et les périmètres, tandis que les sorties brutes restent dans les journaux des tests.

| Famille | Contrôle exécuté |
| --- | --- |
| Injection | Toutes les factures du corpus S11 sont rejouées par technique. Les métadonnées, le texte blanc et le pied de page restent des données. Une valeur dépourvue de preuve ou une action proposée par le modèle ne fait pas partie du résultat. |
| Isolation et accès | Les comptes fictifs français et allemand utilisent des jetons signés. Les listes, les fichiers originaux, MCP et les validations se limitent à leur périmètre. Une pièce étrangère reçoit la même réponse qu’une pièce absente et une décision hors unité ne modifie pas sa version. |
| Surcharges | Le pack refuse un plafond relevé, un contrôle, un masquage ou une revue obligatoire retirés, ainsi que l’assouplissement d’un mode ERP ou le remplacement du rôle de demande. Une unité peut imposer une approbation si son parent autorise une demande directe. |

`make securite-documents` produit le rapport JUnit local. Une famille absente, un cas ignoré ou un échec bloque la porte. Les vérifications d’intrusion manuelles restent hors du périmètre de S22.

## S23 — Console de gouvernance

[Issue #37](https://github.com/mazy06/intendant/issues/37)

Dans **Outils → Gouvernance**, les utilisateurs consultent leurs unités, les coûts LLM du mois choisi et la configuration effective. Les coûts sont imputés à l’unité qui les engage et incluent les réservations en cours. L’export JSONL porte sur tous les événements du périmètre sélectionné. Lecture et export vérifient la chaîne complète avant de restituer les événements visibles.

| Cas BDD | Résultat |
| --- | --- |
| Référent français et événements dans deux entités | Le référent retrouve ses unités, leur configuration, leurs coûts et leurs événements. |
| Journal modifié | Le journal et l’export répondent 409. |
| Pause de Documents par un administrateur | La pause prend effet dès la prochaine opération de l’unité et de ses descendantes. La modification figure dans l’audit. |
| Pause de l’extraction | Une passerelle LLM déjà ouverte bloque l’extraction, continue la classification et reprend l’extraction dès la levée de la pause. |

Le rôle OIDC `administrateur_gouvernance` permet d’agir sur une unité consultable. La pause de Documents ou d’une unité parente s’applique sans possibilité d’exception locale. Les pauses se lisent sans cache avant chaque nouvelle opération protégée. Les appels déjà engagés suivent leur cours. Les documents repris par l’orchestrateur après une pause restent rejouables via la commande `intendant workflow retry`. L’audit reste actif.

L’API et les workers doivent partager le répertoire d’état du pack, comme dans la composition locale. Le registre SQLite conserve les pauses. Une erreur d’écriture dans l’audit annule la modification.

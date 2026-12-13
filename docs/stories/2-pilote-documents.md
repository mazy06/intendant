# Pilote Produit A — factures

L’[issue de pilotage](https://github.com/mazy06/intendant/issues/49) porte sur un pilote de quatre à six semaines avec une organisation partenaire. Le parcours de démonstration constitue une recette technique. Le bilan du pilote repose sur les mesures recueillies avec l’équipe partenaire.

La simulation Baitly prolonge ce cadrage avec une recette SMTP, IMAP et Odoo ainsi qu’une grille de mesure métier. [Dossier Baitly](2-pilote-baitly.md)

## Avant la première facture

- Désigner un sponsor, un référent comptable, un contact ERP et un contact sécurité. Choisir une unité, un canal de réception, un ERP de test et les utilisateurs habilités.
- Délimiter les types de facture et les exceptions à traiter. Convenir des données accessibles, de leur hébergement, de la rétention et des conditions d’arrêt avec le partenaire. [Méthodologie client](../../cadrage/09-methodologie-client.md)
- Vérifier le routage vers l’unité, les droits de validation, l’accès à l’ERP de test et la traçabilité. Rejouer une facture valide, un doublon, un écart de montant et un changement d’IBAN avec les pièces fictives du [kit de démonstration](../demo/kit-avant-vente.md).
- Définir les seuils de succès et la taille de l’échantillon avant la collecte. Pour comparer à volume et difficulté comparables, suivre a minima les pièces standard, les exceptions et les pièces exclues.

## Déroulement

| Période | Travail | Preuve |
| --- | --- | --- |
| Semaine 1 | Mesurer le traitement manuel de référence, puis comparer les résultats Intendant au traitement de référence en lecture seule. | Échantillon, temps de traitement, écarts et motifs d’exclusion. |
| Semaines 2 à 4 | Examiner les contrôles et les décisions dans Intendant. Après accord, créer des brouillons dans l’ERP de test et vérifier les liens depuis les pièces. | Décision, preuve de contrôle, référence du brouillon et délai. |
| Semaines 5 à 6 si nécessaires | Élargir l’échantillon convenu ou confirmer les corrections, puis tenir la revue de sortie. | Synthèse avant/après, écarts résiduels et décision signée. |

Suspendre le traitement si une pièce devient visible hors de l’unité autorisée, si une écriture sort du périmètre ERP convenu ou si une erreur critique se répète. Le référent valide la reprise après vérification de la correction.

## Bilan à renseigner avec le partenaire

| Indicateur | Référence | Pilote | Seuil convenu |
| --- | ---: | ---: | ---: |
| Délai du cadrage au premier prototype utilisable | — | — | — |
| Pièces incluses dans l’échantillon | — | — | — |
| Minutes humaines par pièce, relecture et corrections incluses | — | — | — |
| Écarts critiques sur les champs vérifiés / pièces relues | — | — | — |
| Pièces nécessitant une intervention / pièces traitées | — | — | — |
| Délai médian et 95e centile entre réception et brouillon | — | — | — |
| Brouillons erronés ou créés hors périmètre | — | — | — |

Consigner le volume et les exclusions à côté de chaque mesure. Le gain net est la différence entre le temps humain total de référence et le temps humain total observé pendant le pilote à périmètre comparable. La revue de sortie consigne la décision de poursuivre, prolonger ou arrêter, les actions attribuées et la restitution ou suppression des données prévue avec le partenaire.

Les corrections réutilisables rejoignent le jeu d’évaluation après anonymisation et accord avec le partenaire. Conserver pour chaque cas le résultat attendu et un identifiant synthétique.

Si aucun partenaire ne se confirme, conduire la même recette avec un professionnel du métier qui joue le rôle du client. Qualifier les chiffres obtenus de résultats de simulation dans la synthèse.

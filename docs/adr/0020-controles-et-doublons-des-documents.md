# ADR-0020 — Contrôles déterministes et doublons

- **Statut** — Implémenté dans [S17](https://github.com/mazy06/intendant/issues/31)
- **Date** — 2026-12-11
- **Contextes** — `documents`, `socle.orchestration`

## Décisions

- Le graphe lance `controles_deterministes` après la lecture électronique ou l'extraction. Il vérifie le schéma effectif de l'UO et exécute les contrôles déclarés par le type. Il consigne le verdict et les motifs pour chaque pièce, y compris les pièces d'un lot. Une vérification indisponible demande une revue au même titre qu'une anomalie. La validation métier reste une attente explicite du graphe.
- Le calcul des totaux utilise des décimaux et accepte un écart de 0,01 entre HT + TVA et TTC. La date d'émission doit se situer dans les 3 650 jours écoulés, jour courant compris. L'échéance doit être comprise entre la date d'émission et les 730 jours qui la suivent. Une absence de données facultatives peut laisser un contrôle sans objet.
- Les formats et clés SIREN, SIRET, TVA intracommunautaire et IBAN sont vérifiés localement avec [python-stdnum](https://arthurdejong.org/python-stdnum/). Une vérification de format ne confirme ni l'immatriculation active ni le bénéficiaire bancaire. [Règles de la Commission européenne sur les numéros de TVA](https://taxation-customs.ec.europa.eu/taxation/vat/vat-directive/vat-identification-numbers_en)
- Le registre S14 écarte les copies dont l'empreinte binaire est identique dans l'UO. L'index S17 rapproche les autres fichiers d'après l'UO exacte, le fournisseur, le type canonique ou effectif, le numéro normalisé, la devise et le montant. Il compare le montant exact et ses voisins à un centime. Un rapprochement déclenche le signalement `doublon_probable` avec une référence technique vers une pièce correspondante déjà indexée. La décision comptable appartient à l'étape de validation.
- La recherche et l'insertion s'effectuent dans la même transaction. PostgreSQL sérialise les traitements par groupe de clés et SQLite sérialise la transaction d'écriture. L'index conserve des empreintes et des références techniques. Les trois montants candidats sont cherchés par accès indexé, sans balayage des traitements historiques. Le verdict associé à une référence est stable au rejeu.
- Le rapprochement fournisseur lit `referentiel-fournisseurs/<uo>/fournisseurs.json` dans le pack. Le fichier porte son UO exacte et le groupe utilise `_groupe`. Une identité absente ou ambiguë déclenche la revue `fournisseur_inconnu`. Un IBAN différent ou sans référence bancaire pour un fournisseur connu déclenche `changement_iban`. Ces deux revues s'appliquent aux factures et avoirs indépendamment des contrôles configurés.

## Vérification et déploiement

- Le test de contrat du corpus `eti-standard`, graine 42, contrôle les cinq copies exactes sur leurs fichiers rendus et les quatre duplicatas avec leurs champs de référence. Les scénarios BDD vérifient la relève et les contrôles en France et en Allemagne. Les contrats SQLite et PostgreSQL exercent le rejeu, la concurrence et le cloisonnement entre UO.
- Le worker crée l'index au premier usage. Les traitements démarrés avant S17 qui attendent encore sur `attente_controles` restent consultables. S17 s'exécute sur les nouvelles pièces et n'indexe pas automatiquement l'historique.

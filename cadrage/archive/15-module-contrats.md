# 15 — Module Revue de contrats et suivi des obligations

## 1. Problème et valeur
Les contrats (fournisseurs, clients, baux, prestations) sont dispersés entre BU et pays, dans plusieurs langues et formats. Les échéances de renouvellement passent, les pénalités ne sont pas réclamées, les clauses à risque échappent à la revue faute de temps des juristes.

**Valeur :** une revue préalable rapide de chaque contrat entrant selon les règles du groupe, et un portefeuille contractuel structuré avec des alertes d'échéance. Gain direct : renouvellements non désirés évités, risques détectés, temps des juristes concentré sur les vrais sujets.

## 2. Utilisateurs
Juristes groupe et locaux, acheteurs, commerciaux, contrôle de gestion, direction des risques.

## 3. Périmètre fonctionnel

### MVP
- Import de contrats (PDF, Word) depuis un dossier ou la GED ; OCR si nécessaire.
- Extraction des données clés selon le schéma du pack : parties, objet, durée, date d'effet, renouvellement tacite, préavis, montants, pénalités, droit applicable, juridiction, limitation de responsabilité, confidentialité, protection des données.
- **Revue selon un référentiel de positions** (playbook) défini par le groupe et surchargeable par pays : chaque clause est classée conforme, à négocier ou bloquante, avec justification et citation.
- Tableau des contrats et **alertes d'échéance** (préavis de résiliation) envoyées aux responsables.

### V1
- Proposition de rédaction alternative pour les clauses à négocier, issue des clauses de repli du référentiel.
- Comparaison avec le modèle de contrat du groupe (écarts).
- Suivi des obligations : livrables, niveaux de service, rapports dus, avec rappels.
- Recherche dans le portefeuille (« quels contrats fournisseurs plafonnent la responsabilité sous 100 000 € ? »).

### V2
- Lien avec le module Extraction : vérifier qu'une facture respecte le prix contractuel.
- Signature électronique via connecteur (avec validation humaine).

### Hors périmètre
- Avis juridique définitif. Signature sans validation humaine.

## 4. Points d'adaptation
Schéma des données contractuelles, référentiel de positions (groupe + surcharges par pays et droit applicable), circuits de validation selon le montant et le type, langues, GED et outil de gestion des contrats.

## 5. Sécurité spécifique
- Contrats = documents confidentiels : niveau de confidentialité élevé par défaut, routage vers un modèle autorisé pour ce niveau.
- Accès par UO et par type de contrat ; les juristes groupe ont une vue transverse explicite.
- Mention systématique que l'analyse est une aide et non un avis juridique.

## 6. Indicateurs
| Indicateur | Cible MVP |
|---|---|
| Exactitude des données clés extraites | ≥ 95 % |
| Clauses bloquantes détectées sur le jeu de référence | ≥ 95 % (le rappel prime sur la précision) |
| Temps de revue préalable par contrat | −60 % |
| Échéances manquées sur le portefeuille suivi | 0 |

## 7. Compétences FDE développées
Collaboration avec des juristes, formalisation d'un référentiel métier en règles exploitables, documents longs multilingues, compromis précision / rappel expliqué à des non-techniciens.

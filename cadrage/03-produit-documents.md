# 03 — Produit A. Documents

> Regroupe les anciens modules Extraction documentaire et Contrats (archivés dans [archive/](archive/)). **Premier produit construit (noyau) et produit du pilote réel.**

## 1. Problème et valeur
Les équipes comptabilité, achats, administration et juridique ressaisissent ou relisent à la main des documents : factures, avoirs, bons de commande, contrats. Résultat : temps perdu, erreurs de saisie, doublons, échéances contractuelles manquées, risques non détectés.

**Valeur :** transformer un document en données structurées, contrôlées et validées, poussées dans le système cible, avec une piste d'audit. Une seule mécanique, déclinée par **type de document** (schéma + règles) : c'est ce qui rend le produit extensible.

## 2. Mécanique commune
```
Source (email, dossier, GED) → lecture / OCR → classification du type
→ extraction structurée selon le schéma du type (sortie validée, position de chaque champ dans le document)
→ contrôles déterministes du type → calcul de confiance
→ [confiance ≥ seuil et dans les plafonds] action automatique
→ [sinon] file de validation humaine
→ action dans le système cible (brouillon ERP, fiche contrat, alerte) → audit + métriques
```
Un **type de document** se définit dans le pack : schéma JSON, règles de contrôle, seuils, action cible, circuit de validation. Ajouter un type ne demande pas de code.

## 3. Utilisateurs

| Persona | Besoin |
|---|---|
| Comptable fournisseurs | Saisir vite et juste, ne traiter que les exceptions |
| Responsable comptable | Contrôler, clôturer, suivre les volumes |
| Acheteur | Rapprocher facture, commande et contrat |
| Juriste | Revue préalable des contrats, risques signalés |
| Responsable de contrat | Être alerté avant les échéances |
| Administrateur de BU | Paramétrer types, seuils et circuits dans son périmètre |

## 4. Périmètre

### Noyau (factures)
- Ingestion depuis un dossier surveillé et une boîte email.
- Types : facture, avoir, bon de commande.
- Extraction avec score de confiance et position de chaque champ.
- Contrôles : totaux HT + TVA = TTC, formats SIREN / SIRET / TVA intracommunautaire, dates, **doublons**.
- Interface de validation : document à gauche, champs à droite, champs incertains surlignés.
- Action : **brouillon** de facture dans l'ERP (jamais une facture validée) ; export CSV sans ERP.
- Lecture directe des factures électroniques structurées **sans LLM** : Factur-X, UBL et CII (formats de la réforme française), XRechnung (Allemagne).

### Contexte réglementaire de la facturation électronique
> Dates à revérifier avant toute publication.

- **France :** réception des factures électroniques obligatoire pour toutes les entreprises assujetties à la TVA depuis le 1er septembre 2026, émission obligatoire pour les grandes entreprises et les ETI à la même date, puis pour les PME et microentreprises au 1er septembre 2027. Les factures transitent par des **plateformes agréées** (PA, anciennement PDP) ; les transactions B2C et internationales font l'objet d'un **e-reporting**.
- **Allemagne :** réception des factures électroniques B2B obligatoire depuis le 1er janvier 2025 (XRechnung, ZUGFeRD), émission obligatoire progressivement en 2027 et 2028.
- **Peppol :** réseau européen d'échange de factures, utilisé directement dans plusieurs pays et par certaines plateformes agréées.
- **Positionnement du produit :** il ne remplace pas une plateforme agréée. Il se branche en aval (factures reçues via la PA ou l'ERP) et traite ce qui reste hors flux structuré (PDF, scans, documents étrangers, bons de commande). Comme les flux structurés deviennent majoritaires, la valeur se déplace de l'extraction vers les **contrôles, le rapprochement, la codification et la détection d'anomalies**.

### Extension
- Rapprochement facture / commande / réception avec tolérances.
- Fournisseurs inconnus, imputation analytique suggérée.
- Validation automatique sous plafond de montant.
- **Type « contrat »** : extraction des clauses (parties, durée, renouvellement tacite, préavis, pénalités, responsabilité, droit applicable), revue selon un référentiel de positions du groupe surchargeable par pays, **alertes d'échéance**.
- Corrections humaines réinjectées comme cas candidats du jeu d'évaluation.

### Backlog
- Contrôle facture / prix contractuel ; détection de fraude (changement d'IBAN, montant inhabituel) ; connexion directe à une plateforme agréée ou au réseau Peppol ; signature électronique via connecteur.

### Hors périmètre
- Paiement. Validation comptable définitive sans humain. Avis juridique.

## 5. Adaptation (pack et surcharges par UO)
Types de documents et schémas ; règles de contrôle ; seuils et plafonds ; circuits de validation (par montant, par service) ; connecteur cible par UO ; mapping vers le modèle canonique ; langues et formats régionaux ; référentiel de positions contractuelles par pays.

## 6. Sécurité

| Menace (STRIDE) | Exemple | Contrôle |
|---|---|---|
| Usurpation | Faux fournisseur qui envoie une facture | Rapprochement avec le référentiel fournisseurs ; fournisseur inconnu = validation humaine |
| Altération | Document piégé avec instructions cachées | Le document est une donnée, jamais une instruction ; tests d'injection en CI |
| Répudiation | « Ce n'est pas moi qui ai validé » | Audit de chaque validation avec identité et version |
| Divulgation | IBAN, contrats confidentiels visibles par d'autres BU | Cloisonnement par UO, masquage dans les logs, routage des contrats vers un modèle autorisé |
| Déni de service | Envoi massif de documents | Quotas par source et par UO, file asynchrone |
| Élévation de privilège | Action automatique au-delà des droits | Connecteur limité à « lire » et « créer un brouillon » ; plafonds |

Règles fixes : un changement d'IBAN fournisseur passe **toujours** par un humain ; mention que l'analyse de contrat est une aide et non un avis juridique.

## 7. Responsabilités en cas d'erreur (RACI simplifié)

| Activité | Plateforme | Valideur humain | Responsable comptable / juridique | IT client |
|---|---|---|---|---|
| Extraction et contrôles | R | — | I | — |
| Validation sous le seuil | — | R | A | — |
| Paramétrage des seuils automatiques | C | — | A / R | I |
| Brouillon créé dans l'ERP | R | — | A | C |
| Comptabilisation définitive | — | — | A / R | — |

R = réalise, A = responsable final, C = consulté, I = informé.

## 8. Indicateurs (hypothèses à vérifier après mesure de départ)

| Indicateur | Hypothèse cible |
|---|---|
| Précision sur les champs clés (fournisseur, numéro, date, montants) | ≥ 95 % |
| Documents traités sans correction | ≥ 60 % |
| Temps humain par document | nette baisse par rapport à la saisie manuelle, à chiffrer |
| Coût LLM par document | à mesurer, objectif de quelques centimes |
| Doublons détectés | 100 % sur le jeu de test |
| Clauses contractuelles bloquantes détectées (extension) | ≥ 95 % (le rappel prime sur la précision) |

## 9. Critères d'acceptation du noyau
- Les 3 BU du groupe fictif (voir [12-donnees-demonstration.md](12-donnees-demonstration.md)) traitées **sans modification de code**, avec 2 ERP différents et 2 langues.
- Jeu d'évaluation : documents du générateur + jeu public de reçus ou factures ; scores ventilés par langue et par UO.
- Suite d'injection via documents passée à 100 %.
- Démo bout en bout : email reçu → brouillon dans l'ERP en moins d'une minute.
- **Pilote réel** chez un partenaire avec mesure avant / après.

## 10. Compétences FDE développées
Documents non structurés, sorties structurées, humain dans la boucle, intégration ERP, ROI mesuré, dialogue avec une direction financière et des juristes.

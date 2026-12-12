# ADR 0022 — Brouillons ERP après validation

## Déclenchement et reprise

Le traitement crée la destination uniquement pour une facture approuvée automatiquement ou par un valideur. Une facture corrigée utilise les champs de la version approuvée. Pour un lot, le traitement attend la dernière décision humaine et envoie uniquement les pièces approuvées. Le rejet et le choix d'action `aucune` n'entraînent aucune écriture externe.

L'UO effective désigne le connecteur. Une action CSV explicite ou l'absence de connecteur ERP produit un fichier sous `.intendant/exports-documents/<UO>/`. Une destination ERP déclarée mais indisponible ouvre une reprise technique. La décision humaine et sa version restent enregistrées.

`intendant workflow retry <pack> <identifiant>` reprend l'étape d'envoi sous verrou du traitement, y compris si le processus a été interrompu pendant l'écriture. La référence opaque dépend de l'UO et de l'identité de la pièce. Elle est unique en base côté ERP. Après une réponse perdue, l'adaptateur recherche cette référence avant toute nouvelle création. Un brouillon devenu invisible au compte après comptabilisation reste protégé par la contrainte unique. L'opérateur peut alors retrouver la pièce depuis l'ERP.

## Contrat comptable

Les adaptateurs lisent le fournisseur par sa TVA et créent une facture fournisseur à une ligne de synthèse en euros. Les totaux transmis doivent se réconcilier exactement. Odoo recherche une taxe d'achat compatible et ERPNext utilise le compte de TVA paramétré. L'imputation sur commande, les lignes détaillées, les avoirs, les devises étrangères et les taxes multiples restent hors de ce périmètre. Un paramétrage indisponible ou ambigu demande une intervention. Le brouillon doit être relu dans l'ERP avant comptabilisation.

Les clés à privilèges limités proviennent des comptes Produit A. Le port se limite à l'enregistrement d'un brouillon et les clients émettent des requêtes de lecture et de création. Le connecteur ne transmet aucune donnée bancaire ni commande de validation, de paiement ou de mise à jour. L'audit contient l'UO, une référence opaque et le statut, sans contenu de facture ni réponse brute de l'ERP.

## Configuration et mise à niveau

Le pack conserve les références d'endpoint `connectors.erp.endpoint`. L'API et le worker doivent disposer des références résolues, par exemple `ODOO_FR_URL` et `ERPNEXT_DE_URL` pour le pack Exemple Industries. Les variables de connecteur sont distinctes de celles du compte d'injection S12.

| Adaptateur | Variables d'exécution |
|---|---|
| Odoo | `INTENDANT_ODOO_DRAFT_DATABASE`, `INTENDANT_ODOO_DRAFT_API_KEY`, `INTENDANT_ODOO_DRAFT_EXPENSE_ACCOUNT` (compte de charge), `INTENDANT_ODOO_DRAFT_TAX_ID` (taxe d'achat si plusieurs taxes correspondent) |
| ERPNext | `INTENDANT_ERPNEXT_DRAFT_API_KEY`, `INTENDANT_ERPNEXT_DRAFT_API_SECRET`, `INTENDANT_ERPNEXT_DRAFT_COMPANY`, `INTENDANT_ERPNEXT_DRAFT_EXPENSE_ACCOUNT`, `INTENDANT_ERPNEXT_DRAFT_TAX_ACCOUNT` |

Sur des ERP de démonstration existants, réexécuter leurs initialiseurs pour appliquer les contraintes de référence. Odoo utilise le champ `x_intendant_draft_key` de l'extension `intendant_brouillons`. ERPNext utilise le champ unique `intendant_ref` sur `Purchase Invoice`. Le fournisseur doit être présent dans le référentiel de l'ERP. Les traitements déjà terminés avant S19 ne sont pas rejoués.

Avec Docker Compose, fournir les variables ci-dessus dans l'environnement de lancement avant de recréer l'API et le worker. Les deux services chargent aussi `/run/demo/s19.env` si ce fichier existe dans le volume de secrets local. Les endpoints internes du profil ERP sont `http://odoo:8069` et `http://erpnext-frontend:8080`. Utiliser les clés du Produit A exportées par les initialiseurs locaux et les comptes de charge et de TVA de la société de démonstration.

Dans « Pièces reçues », le lien vers le brouillon utilise `connectors.erp.web_url`, l'adresse navigateur effective de l'UO. Le statut affiché est le résultat de l'envoi enregistré par Intendant.

## Vérification locale du 12 décembre 2026

Deux factures UBL fictives ont été envoyées à GreenMail par SMTP, relevées par IMAP avec un relais TLS local et traitées par le worker Redis. La validation a été effectuée via l'API avec le compte de démonstration. La durée va de l'acceptation SMTP à la réponse de l'ERP confirmant le brouillon. Elle inclut la relève déclenchée et la validation par l'API.

| ERP | Facture | Brouillon vérifié | Durée |
|---|---|---|---:|
| Odoo | `S19-FR-CAD732F4` | `account.move` 1, état `draft`, 120,00 € TTC | 5,66 s |
| ERPNext | `S19-DE-27B9424C` | `ACC-PINV-2026-00001`, état `docstatus=0`, 119,00 € TTC | 5,39 s |

[Odoo JSON-2](https://www.odoo.com/documentation/19.0/developer/reference/external_api.html) · [API REST Frappe](https://docs.frappe.io/framework/user/en/api/rest) · [Factures d'achat ERPNext](https://docs.frappe.io/erpnext/purchase-invoice)

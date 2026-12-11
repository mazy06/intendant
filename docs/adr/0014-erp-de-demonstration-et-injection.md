# ADR-0014 — ERP de démonstration en conteneurs et injection du groupe fictif

- **Statut :** accepté
- **Date :** 2026-12-11
- **Contexte(s) métier concerné(s) :** `demo`, `socle` (compose)

## Contexte
Le produit A crée des brouillons de facture dans l'ERP de chaque BU. Pour le montrer, la démonstration doit fournir deux ERP différents, peuplés avec le groupe fictif de S9 à S11 : Odoo pour Exemple France (deux BU dans une seule société) et ERPNext pour Exemple Deutschland (S12, [#26](https://github.com/mazy06/morphic-ai/issues/26)). Choix validés à la DoR : une commande d'injection séparée de la génération, Odoo 19 et ERPNext v16, les BU françaises en comptes analytiques, la mesure des 15 minutes dans un workflow nocturne.

## Options étudiées
| Sujet | Option retenue | Écartée | Raison |
|---|---|---|---|
| Commande | **`intendant demo inject --from demo/`** | `intendant demo generate --inject` | La génération reste hors ligne et déterministe ; l'injection se rejoue seule |
| BU dans Odoo | **Un plan analytique « Unités organisationnelles », un compte par UO** | Une société Odoo par BU | Une seule entité juridique (TVA, SIREN) ; ERPNext utilise de même un centre de coût |
| API ERPNext | **REST de Frappe (`/api/resource`), clé et secret en en-tête** | Bibliothèque `frappe-client` | Même client `urllib` que pour Odoo, aucune dépendance |
| API Odoo | **JSON-2 (`/json/2/<modèle>/<méthode>`, clé d'API en en-tête)** | XML-RPC, prévu dans l'issue | XML-RPC est déprécié depuis Odoo 19 et sera retiré ; JSON-2 n'a besoin que de la clé, sans identifiant |
| Client HTTP | **Bibliothèque standard (`urllib`)** | httpx, requests | Aucune dépendance de plus pour une dizaine d'appels JSON |
| Rejeu | **Clé métier par objet**, recherche puis création des absents | Journal d'injection local | L'ERP fait foi : un rejeu après interruption reprend là où il s'est arrêté, même depuis une autre machine |

## Décision
- Le domaine (`domain/injection.py`) découpe un jeu en un chargement par entité : ses fournisseurs, le catalogue produits commun, les UO de ses commandes, ses commandes et réceptions. Les factures ne sont pas injectées : elles arrivent par le produit A.
- Le cas d'usage `InjectDemoGroup` relit le jeu écrit (`DatasetReader`) et confie chaque entité à son ERP (`ErpInjector`). Une entité sans ERP configuré est signalée, pas en erreur. Une `ErpInjectionError` interrompt l'injection (code 1) ; la relancer la reprend.
- Clés métier dans Odoo : `res.partner.ref`, `product.product.default_code`, nom du compte analytique, `purchase.order.name`. La réception est le bon de la commande, renommé du numéro de réception, validé sans reliquat avec les quantités reçues. Les prestations (unité H) sont des services : la quantité reçue est saisie sur la ligne.
- Deux comptes techniques par ERP, avec leur clé d'API écrite dans le volume des secrets : `intendant-injection` (référentiels, achats, stock) et `intendant-produit-a` (lecture et brouillons). Dans Odoo, le module `intendant_brouillons` le limite par des règles d'enregistrement à l'écriture sur les brouillons de facture et d'avoir fournisseur, et refuse en plus toute valeur de `state` ou de `move_type` hors de ce périmètre ainsi que la validation, l'annulation et la remise en brouillon. Une pièce validée reste donc hors de sa portée, quel que soit le chemin d'appel. Dans ERPNext, son rôle n'a ni droit de validation (submit), ni d'annulation, ni de suppression.
- Les clés d'API Odoo sont émises sans expiration (Odoo 19 l'autorise en superutilisateur, au nom du compte technique) : la démonstration est locale, le port est lié à 127.0.0.1.
- Clés métier dans ERPNext : champ personnalisé `intendant_ref` (fournisseur, commande, réception), `item_code`, nom du centre de coût. Fournisseurs numérotés en série (SUP-…), pour que des homonymes coexistent. Commandes et réceptions créées déjà validées (`docstatus` 1) : une interruption ne laisse aucun brouillon.
- Images épinglées par empreinte. Suite de contrat de `ErpInjector` passée par l'ERP en mémoire, Odoo et ERPNext (`INTENDANT_TEST_ODOO_*`, `INTENDANT_TEST_ERPNEXT_*`).

## Conséquences
- Profil `erp` lourd : 2,3 Go pour Odoo, 5,1 Go pour ERPNext (décompressés). Il n'est pas lancé dans la CI des PR ; le workflow nocturne `demo-erp` mesure les 15 minutes.
- Injection du jeu `eti-standard` : 543 objets dans Odoo en 48 s, 391 dans ERPNext en 37 s ; rejeu sans création en moins de 4 s pour les deux.
- Une réception partielle est soldée sans reliquat dans Odoo, mais laisse la commande ERPNext « à recevoir et facturer » : le rapprochement du produit A doit accepter les deux.
- Le compte du produit A ne peut pas supprimer ses brouillons : les essais de sécurité en laissent dans l'Odoo de démonstration.

# ADR 0021 — Décision et validation des documents

## Décision automatique

Le traitement prend une décision par pièce après S17. Il compare le score le plus bas des valeurs extraites au seuil le plus strict entre le type et l'unité. Chaque valeur doit avoir une preuve sur l'original. Les preuves textuelles ou OCR comportent un score et une zone. Une valeur dont la provenance XML est établie vaut 1. La lecture d’une facture électronique complète transmet cette origine pour chaque champ à la décision, même en l’absence de zone visuelle. Une valeur sans preuve disponible impose une revue.

L'approbation automatique exige aussi un bilan conforme, au moins un contrôle conforme, aucun motif de revue et un montant en euros qui respecte les deux plafonds. Le calcul utilise la valeur absolue du TTC, ou du HT pour un bon de commande. Un plafond nul désactive l'automatisation.

## Validation humaine

La file applique le périmètre de lecture S8 puis les rôles du catalogue de l'unité. Un seul valideur disposant d'un rôle du palier applicable peut décider. Sans montant exploitable en euros, le dernier palier s'applique. L'API lit la liste des rôles dans la revendication OIDC signée `intendant_roles`. Le realm de démonstration la configure à l'import initial. Sur un realm existant, ajouter le mapper au jeton d'accès du client Intendant et affecter les rôles aux comptes habilités, puis renouveler leur session.

La décision humaine vérifie la version et le schéma sous le verrou du traitement. Une correction ou un rejet demande un motif. Une correction de montant déclenche une nouvelle vérification du rôle. L'audit enregistre l'acteur, la référence opaque, la version et le verdict. Le checkpoint conserve le motif et les anciennes et nouvelles valeurs sous forme de candidat d'évaluation. Les preuves qui portaient sur une valeur corrigée sont retirées. La publication éventuelle de ce candidat en mémoire fournisseur reste un parcours distinct.

Le checkpoint conserve la file et les décisions après redémarrage. Dans un lot, chaque pièce conserve sa version et son verdict et les autres restent disponibles à la validation. Le verdict du lot agrège la clôture du traitement. S19 devra consommer les verdicts de chaque pièce pour créer ses brouillons ERP. Les attentes enregistrées avant S18 gardent leur parcours de reprise historique.

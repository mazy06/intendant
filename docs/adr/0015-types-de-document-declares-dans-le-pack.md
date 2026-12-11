# ADR-0015 — Types de document déclarés dans la configuration du pack

- **Statut :** accepté
- **Date :** 2026-12-11
- **Contexte(s) métier concerné(s) :** `documents` (nouveau), `organisation`, `shared_kernel`

## Contexte
Le produit A applique une seule mécanique à plusieurs types de document : facture, avoir, bon de commande, puis ceux que chaque client ajoute ([fiche 03](../../cadrage/03-produit-documents.md), section 2). « Ajouter un type ne demande pas de code » (S13, [#27](https://github.com/mazy06/morphic-ai/issues/27)). Un type porte des règles de sécurité (seuil de confiance, plafond, contrôles, revue humaine obligatoire) qu'aucune BU ne doit pouvoir assouplir, comme les autres paramètres du pack (S1).

## Options étudiées
| Sujet | Option retenue | Écartée | Raison |
|---|---|---|---|
| Emplacement | Sous `products.documents.types.<nom>`, dans `pack.yaml` et les surcharges | Un fichier `types/<nom>.yaml` par type | Réutilise la fusion (S1), le JSON Schema (S2), l'origine de chaque valeur et `pack resolve` ; pas de deuxième mécanique de fusion |
| Règles de sécurité par type | Joker d'un segment dans la politique de fusion (`types.*.max_auto_amount: plafond`) | Une stratégie par type nommé | Un nouveau type est couvert sans toucher à la politique |
| Contrôles | Catalogue fermé et nommé, codé par le produit | Langage d'expression (JSONLogic, CEL) | Aucun code fourni par le pack ; testable ; surface d'attaque minimale |
| Champs | JSON Schema (draft 2020-12), vérifié au chargement | Liste de champs simplifiée | Expressif, standard, réutilisable comme sortie structurée de l'extraction (S16) |
| Circuit | Paliers par montant croissant, le dernier sans limite | Liste de rôles unique | Couvre « circuits par montant » de la fiche ; l'exécution reste en S18 |
| Règles hors fusion | Port `PackRule` déclaré par `organisation`, implémenté par `documents`, branché dans `bootstrap` | `organisation` qui importe `documents` | Le socle de configuration ne connaît aucun produit ; `pack validate` applique les règles de chaque produit |

## Décision
- La politique de fusion accepte `*` pour exactement un segment ; un chemin exact l'emporte. Pour chaque type : `controls`, `human_review_always` et `fields.required` en `ensemble_croissant`, `auto_validate_threshold` en `plancher`, `max_auto_amount` en `plafond`.
- Aucun type ne valide sans humain plus largement que son UO : son plafond ne dépasse pas `products.documents.max_auto_amount` et son seuil n'est pas sous `products.documents.auto_validate_threshold`. Sans cela, une BU qui déclare un nouveau type échapperait au plafond du groupe, puisque la fusion n'a rien à comparer pour une valeur nouvelle.
- Les types `facture`, `avoir` et `bon_de_commande` sont livrés dans les valeurs par défaut du produit, prudents (aucune validation automatique) ; le groupe les ajuste et en ajoute.
- Le contexte `documents` vérifie, sur la configuration effective de chaque UO, ce que la fusion ne sait pas exprimer : la règle fixe « un changement d'IBAN passe toujours par un humain », qui s'impose même au groupe ; les paliers ; les champs du modèle canonique visé ; le JSON Schema des champs (méta-schéma, noms en snake_case, aucune référence externe : `$ref`, `$dynamicRef` et `$recursiveRef` restent locaux, `$id` et les ancres sont interdits, et le validateur reçoit un registre vide, si bien qu'aucune référence n'est jamais récupérée sur le réseau ou le disque).
- Chaque violation est rattachée au fichier qui a fixé la valeur fautive ; pour une section (les champs d'un type), au plus bas fichier qui y a fixé une valeur. La configuration effective garde pour cela l'ordre des fichiers fusionnés.
- Le modèle canonique des documents d'achat vit dans le noyau partagé ([modèles canoniques](../modeles-canoniques.md)) : mêmes noms de champs que la vérité terrain du générateur (S10).

## Conséquences
- Positives : un type de document est une donnée du pack, vérifiée par `intendant pack validate` en CI ; `intendant documents types` montre le type effectif et l'origine de chaque valeur.
- Négatives : un contrôle vraiment nouveau demande du code ; les champs d'un type fusionnent feuille par feuille, ce qui impose des noms de champs sans point. Hormis les champs obligatoires, une UO peut modifier la forme d'un champ (motif, longueur) : c'est une décision de format, pas de sécurité, et les champs canoniques restent obligatoires.
- Dette : les paramètres `products.documents.auto_validate_threshold`, `max_auto_amount` et `approval_chain` de S1 et S6 coexistent avec ceux des types ; l'orchestration lira ceux du type à partir de S18.

## Revue
Si un client a besoin d'une règle de contrôle que le catalogue ne peut pas composer, ou si la fusion feuille par feuille des champs devient source d'erreurs.

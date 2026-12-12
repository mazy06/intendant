# Pilote factures simulé chez Baitly

La simulation représente une unité **Baitly · Comptabilité** et un circuit de factures fournisseurs en euros. Le relevé s’effectue depuis une boîte GreenMail dédiée au lot. Le pilote utilise des factures fictives et la société de test existante dans l’Odoo local. Le périmètre et les résultats métier restent propres à cette simulation. [Cadrage du pilote Produit A](2-pilote-documents.md)

## Périmètre de la recette

| Cas | Attendu en observation | Attendu en mode brouillons |
| --- | --- | --- |
| Standard, 120 € TTC | Décision automatique et aucune écriture ERP | Un brouillon Odoo à 120 € |
| Doublon métier | Même référence que la pièce standard, avec un message et un fichier distincts. Revue pour doublon | Le nombre de brouillons pour cette référence reste à un |
| Écart de 2 € | Revue pour incohérence des totaux | Aucune création |
| Changement d’IBAN | Revue avec le motif de changement d’IBAN | Aucune création |
| Plafond dépassé, 1 080 € TTC | Revue au-delà de 1 000 €. Décision comptable simulée, aucune écriture | Un brouillon de 1 080 € après la décision comptable simulée |

La recette mesure le délai entre l’acceptation du message SMTP et la confirmation du brouillon dans Odoo. Elle utilise la vraie relève IMAP avec TLS et le traitement local Intendant. La décision et le refus hors unité passent par les routes de validation, auxquelles le banc de test fournit deux identités fictives. Les deux phases utilisent des packs et états temporaires séparés. Les brouillons identifiables par le préfixe `BAITLY-` restent dans l’ERP de test.

## Résultats de la première recette

Lot `2F001783` du 12 décembre 2026. **10 pièces traitées**, cinq par phase. L’observation a produit **zéro écriture ERP**. La phase brouillons a produit **deux brouillons distincts** et le doublon n’a ajouté aucune écriture. L’écart de totaux et le changement d’IBAN sont restés en revue. Les accès testés hors unité ont reçu un 404.

| Pièce | Odoo | Réception SMTP → brouillon confirmé |
| --- | --- | ---: |
| `BAITLY-2F001783B-STANDARD` | Brouillon 4, 120 € TTC, décision automatique | 2,93 s |
| `BAITLY-2F001783B-PLAFOND` | Brouillon 5, 1 080 € TTC, validation simulée | 2,74 s |

Le délai médian technique de **2,84 s** porte sur deux brouillons. La validation au-delà du plafond a été déclenchée par le banc de test. Le temps humain, le gain net et le délai jusqu’au prototype utilisable par Baitly restent à mesurer lors de l’atelier.

La première tentative a mis en évidence une perte des preuves XML sur les factures électroniques complètes. La lecture conserve désormais ces preuves jusqu’à la décision. Les contrôles et les règles qui imposent une revue restent appliqués.

## Mesure métier avec Baitly

Rejouer les cinq cas une fois dans le circuit manuel de référence, puis avec Intendant. Chronométrer le temps humain actif jusqu’à la décision ou au brouillon, en incluant les contrôles, la relecture et les corrections. Enregistrer les délais d’attente séparément. Pour les exceptions, terminer au même point de décision dans les deux parcours.

| Cas | Manuel, minutes actives | Avec Intendant, minutes actives | Correction ou écart observé |
| --- | ---: | ---: | --- |
| Standard | — | — | — |
| Doublon | — | — | — |
| Écart de totaux | — | — | — |
| Changement d’IBAN | — | — | — |
| Dépassement du plafond | — | — | — |
| **Total** | — | — | — |

Le gain net simulé se calcule comme la différence entre les deux totaux. Consigner également le délai entre le cadrage métier et le premier prototype utilisable, ainsi que les exclusions éventuelles. Une correction confirmée pourra devenir un cas de non-régression avec sa référence fictive, le résultat attendu et l’écart constaté.

## Rejouer en local

GreenMail et Odoo doivent être démarrés dans le Compose Intendant. Le compte Produit A d’Odoo et le fournisseur fictif de la démo doivent déjà être configurés comme pour la recette S19. Le script charge les paramètres depuis le volume de secrets local. [Préparation Odoo S19](../adr/0022-brouillons-erp.md)

```bash
docker compose build api
mkdir -p reports/baitly
docker compose --profile documents --profile erp run --rm --no-deps -T \
  --entrypoint sh -v "$PWD/scripts:/pilot:ro" api \
  -ec '. /run/demo/s19.env; exec python /pilot/pilote_factures_baitly.py' \
  > reports/baitly/recette-technique.json
```

Le rapport JSON indique la référence, les motifs, la décision, les identifiants des brouillons et les délais. Filtrer sur le préfixe du lot indiqué dans le rapport pour retrouver les brouillons dans Odoo.

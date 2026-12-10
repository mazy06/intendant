# ADR-0011 — Générateur de données de démonstration déterministe, hors du cœur

- **Statut :** accepté
- **Date :** 2026-12-10
- **Contexte(s) métier concerné(s) :** `demo` (nouveau), packs de démonstration

## Contexte
Le cadrage (12) demande un seul générateur de groupe fictif, déterministe, dont la vérité terrain alimente les jeux d'évaluation de tous les produits. Choix validés le 2026-12-10 : profil `eti-standard` d'environ 1 500 salariés ; comptes de démonstration existants conservés, salariés générés autour.

## Options étudiées
| Option | Pour | Contre |
|---|---|---|
| **Vocabulaires intégrés + `random.Random` à graine** | Mêmes octets d'une version à l'autre, aucune dépendance | Vocabulaires à maintenir |
| Faker | Données variées, nombreuses langues | Sorties qui changent entre versions : reproductibilité et vérité terrain cassées |
| Données écrites à la main | Simple | Ne passe pas à l'échelle (1 500 salariés, défauts, documents) |

## Décision
- Nouveau contexte `demo`, hexagonal comme les autres ; **aucun contexte métier ni le socle ne l'importent** (contrat d'architecture) : c'est un outil, pas du cœur.
- Un flux aléatoire par domaine (annuaire, fournisseurs, clients, produits, taux), dérivé du profil et de la graine : ajouter un domaine ou changer un volume ne modifie pas les autres données.
- Le générateur produit des **données** (annuaire SCIM, référentiels, vérité terrain) ; la **configuration** (pack) reste écrite à la main, un pack par profil. La vérité terrain des droits est calculée indépendamment de l'application et comparée à l'import réel en BDD.
- Identifiants fictifs mais valides (SIREN à clé de Luhn, TVA, IBAN mod 97 sur des banques fictives `999…`), domaines `.test`, marquage `fictif` partout.
- Le générateur n'écrit que dans un dossier vide ou issu d'une génération précédente (manifeste).

## Conséquences
- Toute évolution des vocabulaires change les données : elle passe par la version du générateur (manifeste) et la régénération des jeux d'évaluation.
- S10 à S12 (documents, défauts, injection dans les ERP) étendent ce contexte avec de nouveaux flux.

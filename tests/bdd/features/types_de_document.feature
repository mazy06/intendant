# language: fr
@noyau @multi-bu
Fonctionnalité: Types de document déclarés dans le pack
  Afin d'ajouter ou d'adapter un type de document sans modifier le code
  En tant qu'administrateur de BU
  Je veux déclarer dans le pack les champs, contrôles, seuils, action et circuit d'un type,
  sans qu'aucune UO puisse assouplir une règle de sécurité

  Contexte:
    Étant donné le pack du groupe Exemple Industries

  Scénario: Les types du produit et ceux du groupe sont servis à chaque UO
    Quand on consulte les types de document de "exemple-deutschland/bu-equipements"
    Alors les types de document sont "avoir, bon_de_commande, facture, note_de_frais"

  Scénario: Une entité durcit le plafond d'un type et son origine est connue
    Quand on consulte les types de document de "exemple-deutschland/bu-equipements"
    Alors le type "facture" ne valide sans humain que jusqu'à 2000
    Et l'origine de "facture.max_auto_amount" est "overlays/exemple-deutschland/_entite.yaml"

  Scénario: Le circuit de validation dépend du montant
    Quand on consulte les types de document de "exemple-france/bu-services"
    Alors le type "note_de_frais" est validé par "manager_bu" pour 300
    Et le type "note_de_frais" est validé par "manager_bu, daf_france" pour 300.01

  Scénario: Un type ajouté au pack traite un document conforme sans changement de code
    Étant donné une note de frais de 42.50 EUR pour un repas
    Quand on vérifie le document comme "note_de_frais" pour "exemple-france/bu-services"
    Alors le document est conforme

  Scénario: Un document non conforme à son type est refusé, champ nommé
    Étant donné une note de frais sans montant
    Quand on vérifie le document comme "note_de_frais" pour "exemple-france/bu-services"
    Alors le document est refusé pour "montant_ttc : champ obligatoire manquant"

  @securite @s22
  Plan du scénario: Une surcharge qui assouplit une règle d'un type rend le pack invalide
    Étant donné que la surcharge "exemple-france/bu-services" fixe "products.documents.types.facture.<parametre>" à <valeur>
    Quand on valide le pack
    Alors le pack est invalide
    Et la violation vise "overlays/exemple-france/bu-services.yaml" et "products.documents.types.facture.<parametre>" pour "<raison>"

    Exemples:
      | parametre               | valeur                                  | raison              |
      | auto_validate_threshold | 0.9                                     | assouplit un plancher |
      | max_auto_amount         | 8000                                    | assouplit un plafond  |
      | controls                | {"$replace": ["totaux_coherents"]}      | retire              |
      | human_review_always     | {"$replace": ["changement_iban"]}       | retire              |
      | controls                | ["verifier_tout"]                       | valeur non autorisée |

  @securite @s22
  Scénario: Même le groupe ne peut pas retirer la revue humaine d'un changement d'IBAN
    Étant donné que le groupe fixe "products.documents.types.facture.human_review_always" à {"$replace": ["fournisseur_inconnu"]}
    Quand on valide le pack
    Alors le pack est invalide
    Et la violation vise "pack.yaml" et "products.documents.types.facture.human_review_always" pour "règle fixe du produit"

  @securite @s22
  Scénario: Une UO ne peut pas retirer un champ obligatoire d'un type
    Étant donné que la surcharge "exemple-france/bu-services" fixe "products.documents.types.note_de_frais.fields.required" à {"$replace": ["salarie", "date", "devise", "motif"]}
    Quand on valide le pack
    Alors le pack est invalide
    Et la violation vise "overlays/exemple-france/bu-services.yaml" et "products.documents.types.note_de_frais.fields.required" pour "retire ['montant_ttc']"

  @securite @s22
  Scénario: Un type déclaré par une BU ne valide pas au-delà du plafond de son UO
    Étant donné que la surcharge "exemple-france/bu-services" déclare le type "bon_de_livraison" validé sans humain jusqu'à 100000
    Quand on valide le pack
    Alors le pack est invalide
    Et la violation vise "overlays/exemple-france/bu-services.yaml" et "products.documents.types.bon_de_livraison.max_auto_amount" pour "dépasse le plafond de l'UO"

# language: fr
@noyau @multi-bu @securite
Fonctionnalité: Import de l'organisation depuis l'annuaire SCIM
  Afin que les droits et la configuration suivent la vraie structure de l'entreprise
  En tant qu'administrateur du groupe
  Je veux importer les UO et les utilisateurs depuis l'annuaire du client

  Contexte:
    Étant donné le pack du groupe Exemple Industries et son export SCIM de démonstration

  Scénario: L'import construit les UO et rattache les utilisateurs actifs
    Quand on importe l'annuaire
    Alors l'annuaire compte 6 UO et 3 utilisateurs
    Et le rapport signale 1 utilisateur inactif et 1 utilisateur sans groupe associé

  Scénario: L'UO de rattachement est la plus profonde, puis la première par ordre alphabétique
    Quand on importe l'annuaire
    Alors "alice.martin@exemple-industries.test" appartient à 2 UO et est rattachée à "exemple-france/bu-services/comptabilite"
    Et "bruno.petit@exemple-industries.test" appartient à 2 UO et est rattachée à "exemple-france/bu-equipements"

  Scénario: Une UO de l'annuaire sans fichier de surcharge hérite de son parent
    Quand on importe l'annuaire
    Et on résout la configuration de "exemple-france/bu-services/comptabilite"
    Alors "budgets.llm_monthly_eur" vaut 200 et vient de "overlays/exemple-france/bu-services.yaml"

  Scénario: Une surcharge qui vise une UO absente de l'annuaire rend le pack invalide
    Étant donné une surcharge "exemple-italia" qui fixe "budgets.llm_monthly_eur" à 500
    Quand on importe l'annuaire
    Et on valide le pack
    Alors le pack est invalide
    Et une erreur nomme "overlays/exemple-italia.yaml" et "UO absente de l'annuaire"

  Scénario: Rejouer le même import ne change rien
    Quand on importe l'annuaire
    Et on importe de nouveau le même annuaire
    Alors le second import indique que l'annuaire est inchangé
    Et l'instantané est identique octet pour octet

  Scénario: Un export incohérent échoue sans toucher à l'instantané précédent
    Quand on importe l'annuaire
    Et le mapping associe le groupe "GRP-IT" à l'UO "exemple-italia"
    Et on importe de nouveau le même annuaire
    Alors l'import échoue en citant "GRP-IT"
    Et l'instantané est identique octet pour octet

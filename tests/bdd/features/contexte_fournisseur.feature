# language: fr
@bdd
Fonctionnalité: Consulter un contexte fournisseur sourcé depuis une facture

  Scénario: Deux factures approuvées donnent des libellés différents pour la même TVA
    Étant donné deux factures du même fournisseur approuvées dans deux unités
    Quand le comptable consulte le contexte à partir de ces factures
    Alors chaque libellé porte sa propre source et la divergence demande une vérification

  Scénario: Retrouver les autres factures depuis une liste filtrée à une pièce
    Étant donné deux factures du même fournisseur approuvées dans deux unités
    Quand le comptable ouvre le contexte depuis la liste filtrée à la première facture
    Alors chaque libellé porte sa propre source et la divergence demande une vérification

  Scénario: Parcourir plusieurs pages de factures approuvées
    Étant donné deux factures du même fournisseur approuvées dans deux unités
    Et une autre facture approuvée et une facture en attente pour ce fournisseur
    Alors les pages du contexte ne contiennent que les factures approuvées sans doublon

  Scénario: Alimenter l’index après sa première consultation
    Étant donné deux factures du même fournisseur approuvées dans deux unités
    Quand le comptable consulte puis reçoit une nouvelle facture approuvée de ce fournisseur
    Alors le contexte retrouve la nouvelle facture sans reparcourir tout l'historique

  Scénario: Valider la divergence de nom sur deux factures sources
    Étant donné deux factures du même fournisseur approuvées dans deux unités
    Quand le comptable retient le nom de la deuxième facture avec un motif
    Alors la décision est visible sur les deux factures avec leurs libellés d'origine

  Scénario: Masquer une décision si une facture source devient inaccessible
    Étant donné deux factures du même fournisseur approuvées dans deux unités
    Quand le comptable retient le nom de la deuxième facture avec un motif
    Et le comptable perd l'accès à la deuxième unité
    Alors la deuxième facture disparaît du contexte et ne peut pas servir de référence

  Scénario: Une révocation annuaire prend effet à la prochaine consultation
    Étant donné deux factures du même fournisseur approuvées dans deux unités
    Quand le comptable perd l'accès à la deuxième unité
    Alors la deuxième facture disparaît du contexte et ne peut pas servir de référence

  Scénario: Une facture en attente ne fournit aucun attribut au référentiel
    Étant donné une facture du fournisseur en attente de validation
    Alors son contexte fournisseur est indisponible

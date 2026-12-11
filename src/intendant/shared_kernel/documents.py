"""Modèles canoniques des documents d'achat (décision D8 du cadrage).

Format commun d'une facture, d'un avoir et d'un bon de commande, quel que soit l'ERP de
l'UO : l'extraction (S15, S16) produit ces champs, les connecteurs (S19) les traduisent
vers Odoo ou ERPNext. Les noms sont ceux de la vérité terrain du générateur de
démonstration (S10). Documentation : docs/modeles-canoniques.md.

Les montants sont des textes décimaux à point (`"1234.50"`), jamais des flottants ; les
dates sont au format ISO 8601 (`2026-03-01`) ; la devise est un code ISO 4217.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CanonicalModel:
    name: str
    required: frozenset[str]
    optional: frozenset[str]


_PARTIES = frozenset(
    {
        "fournisseur_tva",
        "fournisseur_siren",
        "fournisseur_siret",
        "fournisseur_iban",
        "client_nom",
        "client_tva",
    }
)
_INVOICE_REQUIRED = frozenset(
    {"numero", "date", "fournisseur_nom", "total_ht", "total_tva", "total_ttc", "devise"}
)
_INVOICE_OPTIONAL = _PARTIES | {"echeance", "commande", "taux_tva", "lignes"}

CANONICAL_MODELS: Mapping[str, CanonicalModel] = {
    "facture": CanonicalModel("facture", _INVOICE_REQUIRED, _INVOICE_OPTIONAL),
    "avoir": CanonicalModel("avoir", _INVOICE_REQUIRED | {"facture_origine"}, _INVOICE_OPTIONAL),
    "bon_de_commande": CanonicalModel(
        "bon_de_commande",
        frozenset({"numero", "date", "fournisseur_nom", "total_ht", "devise"}),
        frozenset({"fournisseur_tva", "client_nom", "lignes"}),
    ),
}

# Colonnes d'une ligne de document, identiques pour les trois modèles.
LINE_FIELDS = ("reference", "designation", "quantite", "prix_unitaire", "montant_ht")

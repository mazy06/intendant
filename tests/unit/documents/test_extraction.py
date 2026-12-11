"""Vérification locale du lien entre une valeur proposée et sa preuve."""

from __future__ import annotations

import pytest

from intendant.documents.domain.extraction import Box, verified_fields

pytestmark = pytest.mark.unit
BOITE = (12.0, 20.0, 90.0, 30.0)


def _position(page: int, texte: str) -> tuple[Box, ...]:
    return (BOITE,) if page == 1 and texte else ()


@pytest.mark.parametrize(
    ("valeur", "texte"),
    [
        ("F-42", "Facture F-42"),
        ("2026-03-01", "Date 01/03/2026"),
        ("2026-03-01", "Datum 01.03.2026"),
        ("1234.50", "Total TTC 1 234,50 €"),
        ("1234.50", "Gesamt 1.234,50 €"),
        ("EUR", "Total TTC 120,00 €"),
        ("FR7612341234123412341234123", "IBAN FR76 1234 1234 1234 1234 1234 123"),
    ],
)
def test_retient_la_valeur_corroboree(valeur: str, texte: str) -> None:
    preuves = {"champ": {"confiance": 0.9, "citations": [{"page": 1, "texte": texte}]}}
    champs, resultat = verified_fields({"champ": valeur}, preuves, _position)
    assert champs == {"champ": valeur}
    assert resultat == {"champ": {"confiance": 0.9, "zones": [{"page": 1, "boite": list(BOITE)}]}}


@pytest.mark.parametrize(
    ("valeur", "texte", "page", "confiance"),
    [
        ("F-42", "Facture F-420", 1, 0.9),
        ("120.00", "Total 1200,00", 1, 0.9),
        ("120.00", "Total -120,00", 1, 0.9),
        ("120.00", "Total \u2212120,00", 1, 0.9),
        ("F-42", "Facture F-42", 2, 0.9),
        ("F-42", "Facture F-42", 1, True),
        ("F-42", "Facture F-42", 1, float("nan")),
        ("F-42", "Facture F-42", 1, 1.01),
    ],
)
def test_ecarte_une_preuve_invalide(valeur: str, texte: str, page: int, confiance: float) -> None:
    preuves = {"champ": {"confiance": confiance, "citations": [{"page": page, "texte": texte}]}}
    assert verified_fields({"champ": valeur}, preuves, _position) == ({}, {})


def test_ligne_structuree_avec_une_preuve_par_valeur() -> None:
    champs = {"lignes": [{"designation": "Conseil", "quantite": 2}]}
    preuves = {
        "lignes.0.designation": {"confiance": 0.9, "citations": [{"page": 1, "texte": "Conseil"}]},
        "lignes.0.quantite": {"confiance": 0.8, "citations": [{"page": 1, "texte": "2"}]},
    }
    valides, resultat = verified_fields(champs, preuves, _position)
    assert valides == champs
    assert set(resultat) == set(preuves)
    del preuves["lignes.0.quantite"]
    assert verified_fields(champs, preuves, _position) == ({}, {})

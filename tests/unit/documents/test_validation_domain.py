from dataclasses import replace

import pytest

from intendant.documents.domain.document_type import Action, AutoLimits, DocumentType
from intendant.documents.domain.validation import amount_for, plan_for

pytestmark = pytest.mark.unit

KIND = DocumentType("facture", "Facture", {}, (), (), 0.9, 500, Action.NONE, (), "facture")
LIMITS = AutoLimits(max_auto_amount=250, auto_validate_threshold=0.95)


def _piece() -> dict:
    return {
        "champs": {"total_ttc": "-250.00", "devise": "EUR", "lignes": [{"prix": "250.00"}]},
        "preuves": {
            "devise": {"origine": "xml"},
            "total_ttc": {"confiance": 0.95, "zones": [1]},
            "lignes.0.prix": {"confiance": 0.99, "zones": [1]},
        },
        "bilan_controles": "conforme",
        "controles": [{"statut": "conforme"}, {"statut": "non_applicable"}],
    }


def test_applique_le_seuil_le_plus_strict_et_le_montant_absolu() -> None:
    accepted = plan_for(_piece(), KIND, LIMITS)
    assert accepted.automatic
    assert accepted.confidence == 0.95
    assert accepted.threshold == 0.95
    assert plan_for(_piece(), replace(KIND, auto_validate_threshold=0.96), LIMITS).reasons == (
        "confiance_insuffisante",
    )
    assert plan_for(_piece(), replace(KIND, max_auto_amount=249), LIMITS).reasons == (
        "montant_hors_plafond",
    )


@pytest.mark.parametrize(
    "proof",
    [
        {},
        {"confiance": "1", "zones": [1]},
        {"confiance": True, "zones": [1]},
        {"confiance": float("inf"), "zones": [1]},
        {"confiance": 1.01, "zones": [1]},
        {"confiance": 0.99, "zones": []},
    ],
)
def test_revue_sans_preuve_valide(proof: dict) -> None:
    piece = _piece()
    piece["preuves"]["lignes.0.prix"] = proof
    result = plan_for(piece, KIND, LIMITS)
    assert result.confidence is None
    assert result.reasons == ("confiance_insuffisante",)


def test_controles_effectivement_verts_et_configuration_connue() -> None:
    assert plan_for(_piece(), None, LIMITS).reasons == ("type_inconnu",)
    assert "montant_hors_plafond" in plan_for(_piece(), KIND, None).reasons
    piece = _piece()
    piece["controles"] = [{"statut": "non_applicable"}]
    assert plan_for(piece, KIND, LIMITS).reasons == ("controles_a_revoir",)
    piece["controles"] += [{"statut": "conforme"}, {"statut": "anomalie", "motif": "ecart_totaux"}]
    assert plan_for(piece, KIND, LIMITS).reasons == ("controles_a_revoir", "ecart_totaux")


def test_un_bon_de_commande_utilise_le_total_ht() -> None:
    order = replace(KIND, canonical="bon_de_commande")
    assert amount_for({"total_ttc": "250.00", "total_ht": "200.00"}, order) == 200
    assert amount_for({"total_ht": "2e2"}, order) is None

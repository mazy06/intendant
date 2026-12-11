"""Extraction PDF, avec stockage et modèle maîtrisés."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from typing import Any

import pytest

from intendant.documents.application.catalog import DocumentTypeCatalog
from intendant.documents.application.extraction import ExtractDocument, ExtractionReply
from intendant.documents.domain.document_type import DeclaredTypes
from intendant.documents.infrastructure.fields_schema import JsonSchemaFieldsChecker
from tests.fakes.extraction import FixedPdfReader, ReplayedExtractionModel
from tests.fakes.ingestion import InMemoryStore, RecordingAudit

pytestmark = pytest.mark.unit
CONTENT = b"%PDF- Facture F-42"
FINGERPRINT = sha256(CONTENT).hexdigest()
UNIT = "exemple-france"
INPUTS = {"cle": f"{UNIT}/{FINGERPRINT}", "empreinte": FINGERPRINT, "source": "depot"}


@dataclass
class Source:
    def declared(self, org_unit: str) -> DeclaredTypes:
        assert org_unit == UNIT
        values: dict[str, Any] = {
            "label": "Ticket",
            "fields": {
                "type": "object",
                "properties": {"numero": {"type": "string"}, "code": {"type": "integer"}},
                "required": ["numero"],
                "additionalProperties": False,
            },
            "controls": [],
            "human_review_always": ["changement_iban"],
            "action": "aucune",
            "approval": [{"roles": ["comptable"]}],
        }
        return DeclaredTypes({"ticket": values})


def _use_case(model: ReplayedExtractionModel) -> tuple[ExtractDocument, RecordingAudit]:
    store = InMemoryStore()
    store.put(INPUTS["cle"], CONTENT, "application/pdf")
    audit = RecordingAudit()
    catalog = DocumentTypeCatalog(Source(), JsonSchemaFieldsChecker())
    return ExtractDocument(store, FixedPdfReader(), catalog, model, audit), audit


def test_extrait_les_champs_valides_et_audite_sans_la_valeur() -> None:
    model = ReplayedExtractionModel()
    use_case, audit = _use_case(model)

    result = use_case.execute(UNIT, INPUTS)

    assert result.reason is None
    assert result.data["champs"] == {"numero": "F-42"}
    assert result.data["cout_llm_eur"] == "0.03"
    assert audit.events == [
        ("documents.extraction.extraite", UNIT, "extraite", f"depot/{FINGERPRINT}")
    ]


@pytest.mark.parametrize(
    ("payload", "motif"),
    [
        (None, "classification_invalide"),
        ({"type": "hors_catalogue", "piece_unique": True}, "type_inconnu"),
        ({"type": "ticket", "piece_unique": False}, "lot_ambigu"),
    ],
)
def test_classification_bloquee_sans_second_appel(
    payload: dict[str, Any] | None, motif: str
) -> None:
    model = ReplayedExtractionModel(classification=ExtractionReply(payload, Decimal("0.01")))
    use_case, _ = _use_case(model)

    result = use_case.execute(UNIT, INPUTS)

    assert result.reason == motif
    assert result.data["motif_extraction"] == motif
    assert result.data["cout_llm_eur"] == "0.01"
    assert "champs" not in result.data
    assert "pieces" not in result.data
    if motif == "lot_ambigu":
        assert result.data["revues"] == [motif]
    assert model.calls == [(UNIT, "classification")]


def test_echec_fournisseur_conserve_le_cout_du_premier_appel() -> None:
    use_case, _ = _use_case(ReplayedExtractionModel(failure="fournisseur_indisponible"))
    result = use_case.execute(UNIT, INPUTS)
    assert result.reason == "fournisseur_indisponible"
    assert result.data["cout_llm_eur"] == "0.01"


def test_refuse_la_cle_d_une_autre_uo_avant_tout_appel() -> None:
    model = ReplayedExtractionModel()
    use_case, _ = _use_case(model)
    result = use_case.execute(UNIT, {**INPUTS, "cle": f"exemple-deutschland/{FINGERPRINT}"})
    assert result.reason == "reference_invalide"
    assert not model.calls


def test_ecarte_le_champ_facultatif_invalide_avec_sa_preuve() -> None:
    model = ReplayedExtractionModel()
    payload = model.extraction.payload
    assert payload is not None
    payload["champs"]["code"] = "F-42"
    payload["preuves"]["code"] = payload["preuves"]["numero"]
    use_case, _ = _use_case(model)

    result = use_case.execute(UNIT, INPUTS)

    assert result.reason is None
    assert result.data["champs"] == {"numero": "F-42"}
    assert set(result.data["preuves"]) == {"numero"}


def test_json_invalide_reportant_le_cout_du_fournisseur() -> None:
    model = ReplayedExtractionModel(extraction=ExtractionReply(None, Decimal("0.02")))
    use_case, _ = _use_case(model)
    result = use_case.execute(UNIT, INPUTS)
    assert result.reason == "reponse_invalide"
    assert result.data["cout_llm_eur"] == "0.03"

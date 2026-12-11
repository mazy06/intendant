"""Contrat des appels de classification et d'extraction derrière leur port."""

from __future__ import annotations

import json
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from intendant.bootstrap.services import build_llm_gateway
from intendant.documents.application.errors import ExtractionUnavailableError
from intendant.documents.application.extraction import ExtractionReply
from intendant.documents.application.ports import DocumentExtractionModel
from intendant.documents.domain.document_type import Action, DocumentType
from intendant.documents.infrastructure.extraction_llm import GatewayExtractionModel
from tests.fakes.extraction import ReplayedExtractionModel
from tests.fakes.llm import ScriptedProvider

pytestmark = pytest.mark.contract
ROOT = Path(__file__).resolve().parents[2]
UNIT = "exemple-deutschland/bu-equipements"
PAGES = ("Facture F-42",)
KIND = DocumentType("ticket", "Ticket", {"type": "object"}, (), (), 1.0, 0, Action.NONE, ())


def _gateway(tmp_path: Path, provider: ScriptedProvider) -> GatewayExtractionModel:
    # Le routage vient du pack déployé. L'état reste dans le répertoire du test.
    pack = tmp_path / "pack"
    shutil.copytree(
        ROOT / "packs" / "exemple-groupe", pack, ignore=shutil.ignore_patterns(".intendant")
    )
    return GatewayExtractionModel(lambda: build_llm_gateway(pack, provider=provider))


@pytest.fixture(params=["rejeu", "passerelle"])
def model(request: pytest.FixtureRequest, tmp_path: Path) -> DocumentExtractionModel:
    response = {"type": "ticket", "piece_unique": True, "champs": {"numero": "F-42"}, "preuves": {}}
    if request.param == "rejeu":
        reply = ExtractionReply(response, Decimal(0))
        return ReplayedExtractionModel(classification=reply, extraction=reply)
    provider = ScriptedProvider()
    provider._answer = type(provider._answer)(json.dumps(response), 1000, 500)
    return _gateway(tmp_path, provider)


def test_classification_et_extraction_remettent_le_json_et_le_cout(
    model: DocumentExtractionModel,
) -> None:
    classification = model.classify(UNIT, PAGES, (KIND,))
    extraction = model.extract(UNIT, PAGES, KIND)
    assert classification.payload is not None
    assert classification.payload["type"] == "ticket"
    assert classification.cost_eur >= 0
    assert extraction.payload is not None
    assert extraction.payload["champs"] == {"numero": "F-42"}
    assert extraction.cost_eur >= 0


@pytest.mark.parametrize(
    "reply",
    [
        '{"type": "ticket", "type": "autre"}',
        '{"x": NaN}',
        '{"x": 1e999}',
        '{"x":' + "[" * 40 + "0" + "]" * 40 + "}",
        "[]",
        "{",
    ],
)
def test_sortie_mal_formee_est_refusee(tmp_path: Path, reply: str) -> None:
    provider = ScriptedProvider()
    provider._answer = type(provider._answer)(reply, 1000, 500)
    answer = _gateway(tmp_path, provider).classify(UNIT, PAGES, (KIND,))
    assert answer.payload is None


def test_erreur_fournisseur_sanitisee(tmp_path: Path) -> None:
    provider = ScriptedProvider(failing=True)
    with pytest.raises(ExtractionUnavailableError, match=r"^fournisseur_indisponible$"):
        _gateway(tmp_path, provider).classify(UNIT, PAGES, (KIND,))


def test_entree_hors_borne_bloquee_avant_l_appel(tmp_path: Path) -> None:
    provider = ScriptedProvider()
    with pytest.raises(ExtractionUnavailableError, match=r"^entree_llm_hors_borne$"):
        _gateway(tmp_path, provider).classify(UNIT, ("x" * 100_000,), (KIND,))
    assert not provider.calls

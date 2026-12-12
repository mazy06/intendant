import math
import os
from pathlib import Path

import pytest

from intendant.connaissances.application.results import InputError
from intendant.connaissances.domain.search import DIMENSIONS
from intendant.connaissances.infrastructure.local_embeddings import LocalEmbeddings

pytestmark = pytest.mark.contract
MODEL = os.getenv("INTENDANT_TEST_KNOWLEDGE_MODEL")


def _cosine(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True)) / (
        math.hypot(*left) * math.hypot(*right)
    )


def test_local_model_reports_missing_weights(tmp_path: Path) -> None:
    with pytest.raises(InputError, match="poids locaux"):
        LocalEmbeddings(tmp_path).query("exemple")


@pytest.mark.skipif(not MODEL, reason="INTENDANT_TEST_KNOWLEDGE_MODEL absent")
def test_local_model_embeds_related_text_across_languages() -> None:
    assert MODEL
    local = LocalEmbeddings(Path(MODEL))
    query = local.query("Comment renouveler mon badge d'accès après l'avoir perdu ?")
    related, unrelated = local.passages(
        [
            "Melden Sie den Verlust Ihres Zugangsausweises. Sie erhalten einen Ersatzausweis.",
            "Der Jahresabschluss enthält die Bewertung des Anlagevermögens.",
        ]
    )
    assert len(query) == len(related) == len(unrelated) == DIMENSIONS
    assert _cosine(query, related) > _cosine(query, unrelated)

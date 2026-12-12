import os
import uuid

import psycopg
import pytest

from intendant.connaissances.domain.search import DIMENSIONS, Grant, IndexedPassage, Passage
from intendant.connaissances.infrastructure.pgvector_index import PgvectorIndex

pytestmark = pytest.mark.contract
DSN = os.getenv("INTENDANT_TEST_KNOWLEDGE_DATABASE_URL")
VECTOR = (1.0,) + (0.0,) * (DIMENSIONS - 1)


def _row(doc: str, revision: str, text: str, vector: tuple[float, ...]) -> IndexedPassage:
    return IndexedPassage(
        Grant(doc, revision), doc, f"{doc}.md", "fr", Passage(0, len(text), text), vector
    )


@pytest.mark.skipif(not DSN, reason="INTENDANT_TEST_KNOWLEDGE_DATABASE_URL absent")
def test_pgvector_ranks_only_authorized_versions_in_the_requested_catalogue() -> None:
    assert DSN
    with psycopg.connect(DSN) as db:
        db.execute("CREATE EXTENSION IF NOT EXISTS vector")
    store = PgvectorIndex(DSN)
    namespace = uuid.uuid4().hex
    neighbour = uuid.uuid4().hex
    orthogonal = (0.0, 1.0) + (0.0,) * (DIMENSIONS - 2)
    try:
        store.replace(
            namespace,
            [
                _row("fr", "actuel", "autorisé", orthogonal),
                _row("de", "actuel", "interdit plus proche", VECTOR),
                _row("ancien", "périmé", "ancienne révision plus proche", VECTOR),
            ],
        )
        store.replace(
            neighbour, [_row("fr", "actuel", "même identité dans un autre catalogue", VECTOR)]
        )
        grants = [Grant("fr", "actuel"), Grant("ancien", "actuel")]
        [hit] = store.search(namespace, grants, VECTOR, 1)
        assert hit.passage.text == "autorisé"
        assert store.search(namespace, [], VECTOR, 5) == ()
        store.replace(namespace, [])
        assert store.search(namespace, grants, VECTOR, 5) == ()
        assert store.search(neighbour, grants, VECTOR, 5)
    finally:
        store.replace(namespace, [])
        store.replace(neighbour, [])

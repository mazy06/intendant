"""Rangement pgvector et classement exact des seules révisions autorisées."""

from collections.abc import Sequence
from dataclasses import dataclass

import psycopg
from psycopg.types.json import Jsonb

from intendant.connaissances.application.results import CatalogError
from intendant.connaissances.domain.search import Grant, Hit, IndexedPassage, Passage

MODEL = "minilm-multi-384:s30-v1"
_DDL = """
CREATE TABLE IF NOT EXISTS intendant_knowledge_passages (
    catalogue TEXT NOT NULL, modele TEXT NOT NULL, document TEXT NOT NULL,
    revision TEXT NOT NULL, titre TEXT NOT NULL, chemin TEXT NOT NULL, langue TEXT NOT NULL,
    debut INTEGER NOT NULL, fin INTEGER NOT NULL, contenu TEXT NOT NULL,
    embedding vector(384) NOT NULL,
    PRIMARY KEY (catalogue, document, debut)
)
"""
_INSERT = """
INSERT INTO intendant_knowledge_passages
(catalogue, modele, document, revision, titre, chemin, langue, debut, fin, contenu, embedding)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector)
"""
_SEARCH = """
WITH autorises AS MATERIALIZED (
    SELECT p.document, p.titre, p.chemin, p.langue, p.debut, p.fin, p.contenu, p.embedding
    FROM intendant_knowledge_passages AS p
    JOIN jsonb_to_recordset(%s::jsonb) AS a(document text, revision text)
      ON p.document = a.document AND p.revision = a.revision
    WHERE p.catalogue = %s AND p.modele = %s
)
SELECT document, titre, chemin, langue, debut, fin, contenu, embedding <=> %s::vector AS distance
FROM autorises
ORDER BY distance, document, debut
LIMIT %s
"""


@dataclass(frozen=True)
class PgvectorIndex:
    dsn: str

    def replace(self, namespace: str, rows: Sequence[IndexedPassage]) -> None:
        try:
            with psycopg.connect(self.dsn, connect_timeout=5) as db, db.cursor() as cursor:
                # Sérialise le premier CREATE TABLE entre catalogues différents.
                cursor.execute("SELECT pg_advisory_xact_lock(68127340)")
                cursor.execute(_DDL)
                cursor.execute(
                    "DELETE FROM intendant_knowledge_passages WHERE catalogue = %s", (namespace,)
                )
                cursor.executemany(
                    _INSERT,
                    (
                        (
                            namespace,
                            MODEL,
                            row.grant.document,
                            row.grant.revision,
                            row.title,
                            row.path,
                            row.language,
                            row.passage.start,
                            row.passage.end,
                            row.passage.text,
                            _vector_literal(row.vector),
                        )
                        for row in rows
                    ),
                )
        except (psycopg.Error, ValueError):
            raise CatalogError("index pgvector indisponible ou extension vector absente") from None

    def search(
        self,
        namespace: str,
        grants: Sequence[Grant],
        vector: tuple[float, ...],
        limit: int,
    ) -> tuple[Hit, ...]:
        if not grants:
            return ()
        allowed = Jsonb([{"document": x.document, "revision": x.revision} for x in grants])
        try:
            with psycopg.connect(self.dsn, connect_timeout=5) as db:
                rows = db.execute(
                    _SEARCH, (allowed, namespace, MODEL, _vector_literal(vector), limit)
                )
                return tuple(
                    Hit(doc, title, path, language, Passage(start, end, text), distance)
                    for doc, title, path, language, start, end, text, distance in rows
                )
        except (psycopg.Error, ValueError):
            raise CatalogError(
                "index pgvector indisponible : vérifiez la base et l'indexation"
            ) from None


def _vector_literal(vector: tuple[float, ...]) -> str:
    return "[" + ",".join(str(value) for value in vector) + "]"

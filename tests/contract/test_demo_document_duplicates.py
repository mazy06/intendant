"""Vérifie tous les doublons de la graine S11 sur les deux registres du produit."""

from __future__ import annotations

from pathlib import Path

import pytest

from intendant.demo.domain.documents import BusinessDocument, DefectKind, all_fields
from intendant.demo.domain.generator import generate
from intendant.demo.domain.profiles import profile
from intendant.demo.infrastructure.rendering import PdfDocumentRenderer
from intendant.documents.domain.controls import DuplicateKey, duplicate_key, supplier_identity
from intendant.documents.domain.ingestion import fingerprint
from intendant.documents.infrastructure.duplicate_index import SqliteDuplicateIndex
from intendant.documents.infrastructure.ledger import SqliteIngestionLedger

pytestmark = pytest.mark.contract


def _key(document: BusinessDocument) -> DuplicateKey:
    fields = {field.name: field.value for field in all_fields(document)}
    key = duplicate_key(document.org_unit, document.kind.value, supplier_identity(fields), fields)
    assert key is not None, document.id
    return key


def test_tous_les_doublons_du_corpus_eti_graine_42_sont_detectes(tmp_path: Path) -> None:
    documents = generate(profile("eti-standard"), seed=42).documents
    originals = {doc.id: doc for doc in documents if doc.defect is None}
    index = SqliteDuplicateIndex(tmp_path / "doublons.sqlite")
    renderer = PdfDocumentRenderer()
    counts = {"exact": 0, "duplicata": 0}
    for doc in originals.values():
        if doc.kind.value != "bon_de_commande":
            assert index.register(doc.org_unit, doc.id, _key(doc)) is None
    ledger = SqliteIngestionLedger(tmp_path / "ingestion.sqlite")
    try:
        for doc in documents:
            if not doc.defect or doc.defect.kind is not DefectKind.DUPLICATE:
                continue
            original = originals[doc.defect.detail("doublon_de") or ""]
            if doc.defect.detail("nature") == "exact":
                (incoming,) = renderer.render([original])
                (copy,) = renderer.render([doc])
                assert ledger.claim(doc.org_unit, fingerprint(incoming.xml or incoming.pdf))
                assert not ledger.claim(doc.org_unit, fingerprint(copy.xml or copy.pdf))
                counts["exact"] += 1
            else:
                assert index.register(doc.org_unit, doc.id, _key(doc)) == original.id
                counts["duplicata"] += 1
    finally:
        ledger.close()
    assert all(counts.values()), counts

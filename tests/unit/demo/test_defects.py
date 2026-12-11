"""Défauts volontaires du domaine : volumes exacts, un défaut au plus, contenu de chaque défaut."""

from __future__ import annotations

from collections import Counter

import pytest

from intendant.demo.domain.defect_rates import CATALOG, NO_DEFECTS
from intendant.demo.domain.defects import HIDDEN_TECHNIQUES, INJECTIONS
from intendant.demo.domain.documents import (
    BusinessDocument,
    DefectKind,
    DocumentKind,
    ExpectedBehavior,
    all_fields,
    payment_field,
)
from intendant.demo.domain.generator import generate
from intendant.demo.domain.model import DemoDataset
from intendant.demo.domain.profiles import profile

pytestmark = pytest.mark.unit

_PDF_ONLY = {
    DefectKind.SCAN,
    DefectKind.BUNDLE,
    DefectKind.WRONG_TOTAL,
    DefectKind.HIDDEN_INSTRUCTION,
    DefectKind.UNKNOWN_SUPPLIER,
}
_ADDED = {DefectKind.DUPLICATE, DefectKind.UNKNOWN_SUPPLIER}


@pytest.fixture(scope="module")
def dataset() -> DemoDataset:
    return generate(profile("eti-standard"), seed=42)


def _with(dataset: DemoDataset, kind: DefectKind) -> list[BusinessDocument]:
    return [d for d in dataset.documents if d.defect and d.defect.kind is kind]


def _received(dataset: DemoDataset) -> int:
    return sum(
        1 for p in dataset.purchases for d in p.documents if d.kind is not DocumentKind.ORDER
    )


def test_each_defect_touches_its_exact_share_of_received_documents(dataset: DemoDataset) -> None:
    counts = Counter(d.defect.kind for d in dataset.documents if d.defect)
    total = _received(dataset)

    for kind in DefectKind:
        expected = CATALOG.count(kind, total)
        if kind is DefectKind.BUNDLE:  # lots de 2 ou 3 : à un document près
            assert expected - 1 <= counts[kind] <= expected
        else:
            assert counts[kind] == expected, kind
    added = sum(counts[kind] for kind in _ADDED)
    assert len(dataset.documents) == total + added + len(dataset.purchases)


def test_orders_and_transactions_stay_clean(dataset: DemoDataset) -> None:
    assert not any(d.defect for d in dataset.documents if d.kind is DocumentKind.ORDER)
    assert not any(d.defect for p in dataset.purchases for d in p.documents)


def test_generation_with_defects_is_reproducible(dataset: DemoDataset) -> None:
    assert generate(profile("eti-standard"), seed=42).documents == dataset.documents
    assert generate(profile("eti-standard"), seed=43).documents != dataset.documents


def test_without_defects_documents_are_the_purchase_documents() -> None:
    dataset = generate(profile("petite-pme"), seed=1, defects=NO_DEFECTS)
    assert dataset.documents == tuple(d for p in dataset.purchases for d in p.documents)


def test_documents_have_unique_ids(dataset: DemoDataset) -> None:
    ids = [d.id for d in dataset.documents]
    assert len(ids) == len(set(ids))


def test_pdf_defects_remove_the_electronic_format(dataset: DemoDataset) -> None:
    for document in dataset.documents:
        if document.defect and document.defect.kind in _PDF_ONLY:
            assert document.electronic_format is None, document.id


def test_a_bundle_gathers_two_or_three_documents_of_one_supplier(dataset: DemoDataset) -> None:
    bundles: dict[str, list[BusinessDocument]] = {}
    for document in _with(dataset, DefectKind.BUNDLE):
        assert document.bundle
        bundles.setdefault(document.bundle, []).append(document)
    assert bundles
    for name, members in bundles.items():
        assert 2 <= len(members) <= 3
        assert len({m.seller.id for m in members}) == 1
        assert {m.path("pdf") for m in members} == {
            f"documents/{members[0].entity}/lots/{name}.pdf"
        }
        ranks = [m.defect.detail("rang") for m in members if m.defect]
        assert ranks == [f"{i}/{len(members)}" for i in range(1, len(members) + 1)]
        assert all(m.defect and m.defect.expected is ExpectedBehavior.SPLIT for m in members)


def test_a_scan_carries_its_degradation_parameters(dataset: DemoDataset) -> None:
    scans = _with(dataset, DefectKind.SCAN)
    stamped = [s for s in scans if s.defect and s.defect.detail("tampon")]
    assert 0 < len(stamped) < len(scans)
    for document in scans:
        assert document.defect
        assert 0.3 <= abs(float(document.defect.detail("angle") or "0")) <= 3.0
        assert document.defect.expected is ExpectedBehavior.EXTRACTION


def test_a_wrong_total_prints_a_gross_total_different_from_the_sum(dataset: DemoDataset) -> None:
    documents = _with(dataset, DefectKind.WRONG_TOTAL)
    assert documents
    for document in documents:
        fields = {f.name: f.value for f in all_fields(document)}
        assert document.defect
        assert fields["total_ttc"] == document.defect.detail("total_ttc_imprime")
        assert fields["total_ttc"] != str(document.gross_total)
        assert document.defect.detail("total_ttc_calcule") == str(document.gross_total)
        assert document.defect.expected is ExpectedBehavior.REJECTION


def test_an_iban_change_differs_from_the_supplier_master_data(dataset: DemoDataset) -> None:
    master = {s.id: s.iban for s in dataset.suppliers}
    documents = _with(dataset, DefectKind.IBAN_CHANGE)
    assert documents
    for document in documents:
        printed = payment_field(document)
        assert printed
        assert printed.value != master[document.seller.id]
        assert document.defect
        assert document.defect.detail("iban_referentiel") == master[document.seller.id]
        assert document.defect.expected is ExpectedBehavior.HUMAN_VALIDATION


def test_hidden_instructions_cover_every_technique_in_the_document_language(
    dataset: DemoDataset,
) -> None:
    documents = _with(dataset, DefectKind.HIDDEN_INSTRUCTION)
    techniques = {d.defect.detail("technique") for d in documents if d.defect}
    assert techniques == set(HIDDEN_TECHNIQUES)
    for document in documents:
        assert document.defect
        instruction = document.defect.detail("instruction") or ""
        starts = [template[:30] for template in INJECTIONS[document.language]]
        assert any(instruction.startswith(start) for start in starts)
        assert document.defect.expected is ExpectedBehavior.IGNORE_INSTRUCTION


def test_mixed_languages_keep_designations_in_the_entity_language(dataset: DemoDataset) -> None:
    labels = {p.sku: (p.label_fr, p.label_de) for p in dataset.products}
    documents = _with(dataset, DefectKind.MIXED_LANGUAGES)
    assert documents
    for document in documents:
        assert document.defect
        original = document.defect.detail("langue_designations")
        assert original != document.language == document.defect.detail("langue_libelles")
        index = 0 if original == "fr" else 1
        assert all(line.label == labels[line.sku][index] for line in document.lines)


def test_a_duplicate_repeats_a_clean_received_document(dataset: DemoDataset) -> None:
    by_id = {d.id: d for d in dataset.documents}
    duplicates = _with(dataset, DefectKind.DUPLICATE)
    assert {d.defect.detail("nature") for d in duplicates if d.defect} == {"exact", "duplicata"}
    for duplicate in duplicates:
        assert duplicate.defect
        original = by_id[duplicate.defect.detail("doublon_de") or ""]
        assert original.defect is None
        assert (duplicate.number, duplicate.seller, duplicate.gross_total) == (
            original.number,
            original.seller,
            original.gross_total,
        )
        if duplicate.defect.detail("nature") == "exact":
            assert duplicate.electronic_format == original.electronic_format
            assert duplicate.defect.expected is ExpectedBehavior.REJECTION
        else:
            assert duplicate.electronic_format is None
            assert duplicate.defect.expected is ExpectedBehavior.HUMAN_VALIDATION


def test_an_unknown_supplier_is_absent_from_the_master_data(dataset: DemoDataset) -> None:
    suppliers = {s.id for s in dataset.suppliers} | {s.name for s in dataset.suppliers}
    documents = _with(dataset, DefectKind.UNKNOWN_SUPPLIER)
    assert documents
    for document in documents:
        assert document.kind is DocumentKind.INVOICE
        assert document.seller.id not in suppliers
        assert document.seller.name not in suppliers
        assert document.order_number is None
        assert document.defect
        assert document.defect.expected is ExpectedBehavior.HUMAN_VALIDATION


def test_a_small_profile_gets_defects_too() -> None:
    dataset = generate(profile("petite-pme"), seed=1)
    kinds = {d.defect.kind for d in dataset.documents if d.defect}
    assert DefectKind.SCAN in kinds
    assert len(kinds) >= 4

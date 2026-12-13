from datetime import UTC, datetime

from intendant.documents.domain.supplier_context import (
    SupplierObservation,
    SupplierSource,
    supplier_context,
)


def test_context_uses_tax_identity_and_ignores_label_formatting() -> None:
    anchor = SupplierObservation("Atelier Nord", "FR17655830420", SupplierSource("a", "1", "nord"))
    same = SupplierObservation("ATELIER  NORD", anchor.tva, SupplierSource("b", "2", "sud"))
    other = SupplierObservation("Atelier Nord", "DE136695976", SupplierSource("c", "3", "sud"))
    read_at = datetime(2026, 12, 12, tzinfo=UTC)

    context = supplier_context(anchor, (same, other), read_at)

    assert context.tva == anchor.tva
    assert context.observations == (anchor, same)
    assert context.a_verifier is False
    assert context.lu_le == read_at

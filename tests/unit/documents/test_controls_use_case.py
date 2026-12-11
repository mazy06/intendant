"""Le cas d'usage applique le catalogue de l'UO et les revues fixes."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from intendant.documents.application.catalog import DocumentTypeCatalog
from intendant.documents.application.controls import CheckDocuments
from intendant.documents.domain.controls import DuplicateKey, SupplierAccount
from intendant.documents.domain.document_type import DeclaredTypes
from intendant.documents.infrastructure.fields_schema import JsonSchemaFieldsChecker
from intendant.shared_kernel.documents import CANONICAL_MODELS
from tests.fakes.ingestion import RecordingAudit

pytestmark = pytest.mark.unit
UNIT = "fr/services"
ACCOUNT = "FR7699969693287090321739968"
VALUES = {
    "numero": "FAC-42",
    "date": "2026-03-01",
    "fournisseur_nom": "Fournisseur démo",
    "total_ht": "100.00",
    "total_tva": "20.00",
    "total_ttc": "120.00",
    "devise": "EUR",
    "fournisseur_tva": "FR17655830420",
    "fournisseur_iban": ACCOUNT,
}


class Types:
    def declared(self, org_unit: str) -> DeclaredTypes:
        assert org_unit == UNIT
        return DeclaredTypes(
            {
                "facture": {
                    "label": "Facture",
                    "canonical": "facture",
                    "fields": {
                        "type": "object",
                        "properties": {name: {"type": "string"} for name in VALUES},
                        "required": sorted(CANONICAL_MODELS["facture"].required),
                    },
                    "controls": ["date_valide"],
                    "human_review_always": ["changement_iban"],
                    "action": "aucune",
                    "approval": [{"roles": ["comptable"]}],
                }
            }
        )


class Clock:
    def now(self) -> datetime:
        return datetime(2026, 12, 11, tzinfo=UTC)


class UnusedIndex:
    def register(self, org_unit: str, reference: str, key: DuplicateKey) -> str | None:
        pytest.fail(f"contrôle doublon non déclaré : {org_unit}/{reference}/{key.group}")


class Directory:
    def __init__(self, account: SupplierAccount | None) -> None:
        self.account = account

    def bank_identity(self, org_unit: str, supplier: str) -> SupplierAccount | None:
        assert org_unit == UNIT
        assert supplier == "FR:655830420"
        return self.account


@pytest.mark.parametrize(
    ("account", "outcome", "reviews"),
    [
        (SupplierAccount(ACCOUNT), "conforme", []),
        (None, "a_revoir", ["fournisseur_inconnu"]),
        (SupplierAccount(None), "a_revoir", ["changement_iban"]),
    ],
)
def test_controles_declares_et_revues_fournisseur_fixes(
    account: SupplierAccount | None, outcome: str, reviews: list[str]
) -> None:
    audit = RecordingAudit()
    controls = CheckDocuments(
        DocumentTypeCatalog(Types(), JsonSchemaFieldsChecker()),
        UnusedIndex(),
        Directory(account),
        Clock(),
        audit,
    )
    fields = {**VALUES, "total_ttc": "99.00"}
    result = controls.execute(UNIT, "empreinte", {"type": "facture", "champs": fields})

    assert result["champs"] == fields
    assert [row["code"] for row in result["controles"]] == ["date_valide"]
    assert result["bilan_controles"] == outcome
    assert result["revues"] == reviews
    assert audit.events == [("documents.controles", UNIT, outcome, "empreinte")]

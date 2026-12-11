"""Catalogue des types de document d'une UO (couche application, faux adaptateurs)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from intendant.documents.application.catalog import DeclaredTypes, DocumentTypeCatalog
from intendant.documents.application.errors import (
    InvalidDocumentTypesError,
    UnknownDocumentTypeError,
)

pytestmark = pytest.mark.unit

FRAIS: dict[str, Any] = {
    "label": "Note de frais",
    "fields": {"type": "object", "required": ["montant_ttc"]},
    "controls": [],
    "human_review_always": ["changement_iban"],
    "action": "export_csv",
    "approval": [{"roles": ["manager_bu"]}],
}


class FakeSource:
    def __init__(self, types: Mapping[str, Any], origin: str = "pack.yaml") -> None:
        self._types = types
        self._origin = origin
        self.asked: list[str] = []

    def declared(self, org_unit: str) -> DeclaredTypes:
        self.asked.append(org_unit)
        origins = {f"{name}.label": self._origin for name in self._types}
        return DeclaredTypes(self._types, origins)


class FakeFieldsChecker:
    """Refuse un schéma `{"type": "objet"}` et un document sans `montant_ttc`."""

    def schema_problems(self, schema: Mapping[str, Any]) -> tuple[str, ...]:
        return ("type inconnu 'objet'",) if schema.get("type") == "objet" else ()

    def document_problems(
        self, schema: Mapping[str, Any], document: Mapping[str, Any]
    ) -> tuple[str, ...]:
        required = schema.get("required", [])
        return tuple(
            f"{name} : champ obligatoire manquant" for name in required if name not in document
        )


def _catalog(**types: Any) -> DocumentTypeCatalog:
    return DocumentTypeCatalog(FakeSource(types), FakeFieldsChecker())


def test_lists_the_types_of_an_org_unit_with_their_origin() -> None:
    source = FakeSource({"note_de_frais": FRAIS}, origin="overlays/exemple-france/_entite.yaml")

    view = DocumentTypeCatalog(source, FakeFieldsChecker()).types_for("exemple-france")

    assert [t.name for t in view.types] == ["note_de_frais"]
    assert view.origin("note_de_frais", "label") == "overlays/exemple-france/_entite.yaml"
    assert source.asked == ["exemple-france"]


def test_an_invalid_field_schema_is_a_problem() -> None:
    problems = _catalog().check(DeclaredTypes({"frais": FRAIS | {"fields": {"type": "objet"}}}))

    assert [str(p) for p in problems] == ["frais.fields : type inconnu 'objet'"]


def test_an_org_unit_with_an_invalid_type_has_no_catalog() -> None:
    with pytest.raises(InvalidDocumentTypesError) as raised:
        _catalog(frais=FRAIS | {"approval": []}).types_for("exemple-france")

    assert [str(p) for p in raised.value.problems] == [
        "frais.approval : au moins un palier est attendu"
    ]


def test_accepts_a_document_that_matches_its_type() -> None:
    assert (
        _catalog(frais=FRAIS).check_document("exemple-france", "frais", {"montant_ttc": "12.50"})
        == ()
    )


def test_names_the_missing_field_of_a_document() -> None:
    assert _catalog(frais=FRAIS).check_document("exemple-france", "frais", {}) == (
        "montant_ttc : champ obligatoire manquant",
    )


def test_an_unknown_type_is_refused_with_the_known_ones() -> None:
    with pytest.raises(UnknownDocumentTypeError, match=r"contrat.*\['frais'\]"):
        _catalog(frais=FRAIS).check_document("exemple-france", "contrat", {})


def test_origin_of_a_section_is_the_lowest_file() -> None:
    declared = DeclaredTypes(
        {},
        {"f.fields.type": "pack.yaml", "f.fields.required": "overlays/fr.yaml", "f.label": "x"},
        ("produit/defaults.yaml", "pack.yaml", "overlays/fr.yaml"),
    )

    assert declared.origin("f.fields") == "overlays/fr.yaml"
    assert declared.origin("f.canonical") is None

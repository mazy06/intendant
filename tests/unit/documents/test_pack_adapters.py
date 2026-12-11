"""Adaptateurs du pack : types effectifs d'une UO et règle de `intendant pack validate`."""

from __future__ import annotations

from typing import Any

import pytest

from intendant.documents.application.catalog import DocumentTypeCatalog
from intendant.documents.application.errors import DocumentsError
from intendant.documents.infrastructure.fields_schema import JsonSchemaFieldsChecker
from intendant.documents.infrastructure.pack import DocumentTypesPackRule, PackDocumentTypes
from intendant.organisation.public import ResolveEffectiveConfiguration, ValidatePack
from tests.builders.configuration import policy
from tests.fakes.pack import FixedMergePolicyProvider, FixedPackSchema, InMemoryPackSource

pytestmark = pytest.mark.unit

POLICY = FixedMergePolicyProvider(
    policy(
        **{
            "products.documents.types.*.max_auto_amount": "plafond",
            "products.documents.types.*.human_review_always": "ensemble_croissant",
        }
    )
)
FACTURE: dict[str, Any] = {
    "label": "Facture",
    "fields": {"type": "object"},
    "controls": ["doublon"],
    "human_review_always": ["changement_iban"],
    "max_auto_amount": 5000,
    "action": "brouillon_erp",
    "approval": [{"roles": ["comptable"]}],
}
ENTITE_FR = "overlays/exemple-france.yaml"  # entité sans BU


def _types(**types: Any) -> dict[str, Any]:
    return {"products": {"documents": {"types": types}}}


def _pack(group: dict[str, Any], **overlays: dict[str, Any]) -> InMemoryPackSource:
    return InMemoryPackSource({}, group, {"exemple-france": {}, **overlays})


def _catalog(pack: InMemoryPackSource) -> DocumentTypeCatalog:
    source = PackDocumentTypes(ResolveEffectiveConfiguration(pack, POLICY))
    return DocumentTypeCatalog(source, JsonSchemaFieldsChecker())


def _validate(pack: InMemoryPackSource) -> list[tuple[str, str, str]]:
    rule = DocumentTypesPackRule(_catalog(pack))
    violations = ValidatePack(pack, POLICY, FixedPackSchema(), rules=(rule,)).execute()
    return [(v.source, v.path, v.reason) for v in violations]


def test_an_org_unit_sees_its_effective_types_and_their_origin() -> None:
    pack = _pack(
        _types(facture=FACTURE), **{"exemple-france": _types(facture={"max_auto_amount": 2000})}
    )

    view = _catalog(pack).types_for("exemple-france")

    [facture] = view.types
    assert facture.max_auto_amount == 2000
    assert view.origin("facture", "max_auto_amount") == ENTITE_FR
    assert view.origin("facture", "label") == "pack.yaml"


def test_a_pack_without_types_has_an_empty_catalog() -> None:
    assert _catalog(_pack({})).types_for("").types == ()


def test_an_unknown_org_unit_is_a_documents_error() -> None:
    with pytest.raises(DocumentsError, match="exemple-italia"):
        _catalog(_pack({})).types_for("exemple-italia")


def test_an_invalid_pack_is_a_documents_error() -> None:
    pack = _pack(
        _types(facture=FACTURE), **{"exemple-france": _types(facture={"max_auto_amount": 9000})}
    )

    with pytest.raises(DocumentsError, match="pack invalide"):
        _catalog(pack).types_for("exemple-france")


def test_validate_reports_a_broken_rule_from_the_file_that_set_it() -> None:
    pack = _pack(_types(facture=FACTURE | {"human_review_always": ["fournisseur_inconnu"]}))

    assert _validate(pack) == [
        (
            "pack.yaml",
            "products.documents.types.facture.human_review_always",
            "un changement d'IBAN passe toujours par un humain (règle fixe du produit)",
        )
    ]


def test_validate_reports_an_invalid_field_schema_from_its_file() -> None:
    pack = _pack(
        _types(facture=FACTURE),
        **{"exemple-france": _types(facture={"fields": {"type": "objet"}})},
    )

    assert _validate(pack) == [
        (ENTITE_FR, "products.documents.types.facture.fields", "JSON Schema invalide (type)")
    ]


def test_validate_reports_a_missing_parameter_of_a_new_type() -> None:
    incomplete = {k: v for k, v in FACTURE.items() if k != "approval"}
    pack = _pack({}, **{"exemple-france": _types(note_de_frais=incomplete)})

    assert _validate(pack) == [
        (
            ENTITE_FR,
            "products.documents.types.note_de_frais.approval",
            "paramètre obligatoire manquant",
        )
    ]


def test_a_valid_pack_passes_the_rule() -> None:
    assert _validate(_pack(_types(facture=FACTURE))) == []


def test_a_type_declared_below_the_group_is_bounded_by_its_org_unit() -> None:
    group = {"products": {"documents": {"max_auto_amount": 1000, "auto_validate_threshold": 0.95}}}
    generous = FACTURE | {"max_auto_amount": 1_000_000, "auto_validate_threshold": 0.95}
    pack = _pack(group, **{"exemple-france": _types(note_de_frais=generous)})

    assert _validate(pack) == [
        (
            ENTITE_FR,
            "products.documents.types.note_de_frais.max_auto_amount",
            "1000000 dépasse le plafond de l'UO (products.documents.max_auto_amount : 1000)",
        )
    ]

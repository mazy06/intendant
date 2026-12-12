from dataclasses import replace

import pytest

from intendant.connaissances.domain.catalog import Directory, Document, Finding, Group, review

pytestmark = pytest.mark.unit
DOCUMENT = Document(
    "fiche", "fiche.md", "Fiche", "fr", "fr/services", ("services",), "Contenu fictif."
)
DIRECTORY = Directory(
    frozenset({"fr/services", "fr/services/compta", "fr/services-prestation", "fr"}),
    {
        "services": Group("fr/services", frozenset({"1"}), False),
        "compta": Group("fr/services/compta", frozenset(), False),
        "autre": Group("fr/services-prestation", frozenset(), False),
        "parent": Group("fr", frozenset(), False),
        "personnel": Group(None, frozenset({"1", "2"}), False),
        "imbrique": Group("fr/services", frozenset(), True),
    },
)


@pytest.mark.parametrize(
    ("unit", "groups", "finding"),
    [
        ("fr/services", ("services", "compta"), None),
        (None, ("personnel",), None),
        ("fr/inconnue", ("services",), Finding("fiche", "unite_inconnue")),
        ("fr/services", (), Finding("fiche", "acl_vide")),
        ("fr/services", ("inconnu",), Finding("fiche", "groupe_inconnu", "inconnu")),
        ("fr/services", ("autre",), Finding("fiche", "partage_hors_unite", "autre")),
        ("fr/services", ("parent",), Finding("fiche", "partage_hors_unite", "parent")),
        ("fr/services", ("personnel",), Finding("fiche", "partage_hors_unite", "personnel")),
        ("fr/services", ("imbrique",), Finding("fiche", "groupe_imbrique", "imbrique")),
    ],
)
def test_admission_depends_on_declared_unit_and_group(
    unit: str | None, groups: tuple[str, ...], finding: Finding | None
) -> None:
    result = review(replace(DOCUMENT, unit=unit, groups=groups), DIRECTORY)
    assert result == (() if finding is None else (finding,))

from __future__ import annotations

import pytest

from plateforme.organisation.domain.org_unit import InvalidOrgUnitPathError, OrgUnitPath

pytestmark = pytest.mark.unit


def test_lineage_goes_from_root_to_leaf() -> None:
    path = OrgUnitPath("exemple-france/bu-services")

    assert path.lineage() == (
        OrgUnitPath("exemple-france"),
        OrgUnitPath("exemple-france/bu-services"),
    )


def test_empty_path_is_the_group_with_no_lineage() -> None:
    assert OrgUnitPath("").lineage() == ()


@pytest.mark.parametrize(
    "raw",
    [
        "../secrets",
        "exemple-france/../..",
        "/exemple-france",
        "exemple-france/",
        "Exemple France",
        "bu_é",
    ],
)
def test_malformed_paths_are_rejected(raw: str) -> None:
    with pytest.raises(InvalidOrgUnitPathError):
        OrgUnitPath(raw)

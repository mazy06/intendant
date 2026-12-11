"""Cas d'usage de l'annuaire, avec faux adaptateurs : import, requêtes, cohérence du pack."""

from __future__ import annotations

import pytest

from intendant.organisation.application.configuration import (
    ResolveEffectiveConfiguration,
    ValidatePack,
)
from intendant.organisation.application.directory import DirectoryQueries, ImportDirectory
from intendant.organisation.application.errors import (
    DirectoryNotImportedError,
    UnknownMemberError,
    UnknownOrgUnitError,
)
from intendant.organisation.domain.configuration import MergePolicy
from intendant.organisation.domain.directory import (
    DirectoryExport,
    DirectoryGroup,
    DirectoryImportError,
    DirectoryUser,
    GroupMapping,
    build_directory,
)
from intendant.organisation.domain.org_unit import OrgUnitPath
from tests.fakes.audit import RecordingAuditTrail
from tests.fakes.pack import (
    FixedMergePolicyProvider,
    FixedPackSchema,
    InMemoryDirectoryRepository,
    InMemoryDirectorySource,
    InMemoryPackSource,
)

SERVICES = OrgUnitPath("fr/services")
COMPTA = OrgUnitPath("fr/services/compta")
MAPPINGS = (GroupMapping("SERVICES", SERVICES), GroupMapping("COMPTA", COMPTA))
EXPORT = DirectoryExport(
    (
        DirectoryUser("u1", "alice@exemple.test", True),
        DirectoryUser("u2", "bob@exemple.test", False),
    ),
    (DirectoryGroup("g1", "SERVICES", ("u1", "u2")), DirectoryGroup("g2", "COMPTA", ("u1",))),
)
POLICIES = FixedMergePolicyProvider(MergePolicy({}))

pytestmark = pytest.mark.unit


def _pack(overlays: dict[str, dict[str, object] | None] | None = None) -> InMemoryPackSource:
    units = (
        {"fr": None, "fr/services": {"budgets": {"llm_monthly_eur": 200}}}
        if overlays is None
        else overlays
    )
    return InMemoryPackSource({}, {"budgets": {"llm_monthly_eur": 1000}}, units, mappings=MAPPINGS)


def _imported() -> InMemoryDirectoryRepository:
    return InMemoryDirectoryRepository(build_directory(EXPORT, MAPPINGS).directory)


# Import


def test_import_saves_the_directory_and_reports_counts() -> None:
    repository = InMemoryDirectoryRepository()

    report = ImportDirectory(_pack(), repository, RecordingAuditTrail()).execute(
        InMemoryDirectorySource(EXPORT)
    )

    assert (report.org_units, report.users, report.inactive, report.unattached) == (3, 1, 1, 0)
    assert report.changed
    assert repository.saves == 1


def test_reimporting_the_same_export_writes_nothing() -> None:
    repository = _imported()

    report = ImportDirectory(_pack(), repository, RecordingAuditTrail()).execute(
        InMemoryDirectorySource(EXPORT)
    )

    assert not report.changed
    assert repository.saves == 0


def test_inconsistent_export_keeps_the_previous_directory() -> None:
    repository = _imported()
    previous = repository.load()
    broken = DirectoryExport(EXPORT.users, EXPORT.groups[:1])

    with pytest.raises(DirectoryImportError, match="COMPTA"):
        ImportDirectory(_pack(), repository, RecordingAuditTrail()).execute(
            InMemoryDirectorySource(broken)
        )

    assert repository.load() == previous
    assert repository.saves == 0


# Requêtes


def test_member_lookup_gives_units_and_home() -> None:
    member = DirectoryQueries(_imported(), RecordingAuditTrail()).member("alice@exemple.test")

    assert member.org_units == (SERVICES, COMPTA)
    assert member.home == COMPTA


def test_unknown_member_is_an_error_without_echoing_the_name() -> None:
    with pytest.raises(UnknownMemberError) as raised:
        DirectoryQueries(_imported(), RecordingAuditTrail()).member("bob@exemple.test")

    assert "bob" not in str(raised.value)


def test_queries_before_any_import_explain_what_to_do() -> None:
    queries = DirectoryQueries(InMemoryDirectoryRepository(), RecordingAuditTrail())

    assert not queries.imported()
    with pytest.raises(DirectoryNotImportedError, match="intendant directory import"):
        queries.member("alice@exemple.test")


# Configuration et validation


def test_unit_known_only_from_the_directory_inherits_its_parent() -> None:
    resolve = ResolveEffectiveConfiguration(_pack(), POLICIES, _imported())

    configuration = resolve.execute(COMPTA).configuration

    assert configuration.values["budgets.llm_monthly_eur"] == 200
    assert configuration.origin("budgets.llm_monthly_eur") == "overlays/fr/services.yaml"


@pytest.mark.parametrize("repository", [None, InMemoryDirectoryRepository()])
def test_unit_unknown_to_pack_and_directory_is_rejected(
    repository: InMemoryDirectoryRepository | None,
) -> None:
    resolve = ResolveEffectiveConfiguration(_pack(), POLICIES, repository)

    with pytest.raises(UnknownOrgUnitError):
        resolve.execute(COMPTA)


def test_overlay_for_a_unit_absent_from_the_directory_invalidates_the_pack() -> None:
    pack = _pack({"fr": None, "fr/services": {}, "it": {"budgets": {"llm_monthly_eur": 500}}})

    violations = ValidatePack(pack, POLICIES, FixedPackSchema(), _imported()).execute()

    assert [(v.source, v.reason) for v in violations] == [
        ("overlays/it.yaml", "UO absente de l'annuaire")
    ]


def test_without_imported_directory_unit_coherence_is_not_checked() -> None:
    pack = _pack({"it": {"budgets": {"llm_monthly_eur": 500}}})

    assert (
        ValidatePack(pack, POLICIES, FixedPackSchema(), InMemoryDirectoryRepository()).execute()
        == ()
    )

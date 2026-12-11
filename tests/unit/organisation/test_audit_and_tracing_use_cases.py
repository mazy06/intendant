"""Actions sensibles du contexte organisation : auditées et tracées, sans donnée personnelle."""

from __future__ import annotations

import pytest

from intendant.organisation.application.configuration import (
    ResolveEffectiveConfiguration,
    ResolveRuntimeConfiguration,
    ValidatePack,
)
from intendant.organisation.application.directory import DirectoryQueries, ImportDirectory
from intendant.organisation.application.errors import (
    AuditUnavailableError,
    DirectoryNotImportedError,
    MissingSecretsError,
    PackUnreadableError,
    UnknownMemberError,
)
from intendant.organisation.application.ports import NO_TRACING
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
from tests.fakes.audit import Recorded, RecordingAuditTrail, RecordingTracer
from tests.fakes.pack import (
    FixedMergePolicyProvider,
    FixedPackSchema,
    InMemoryDirectoryRepository,
    InMemoryDirectorySource,
    InMemoryPackSource,
    InMemorySecretResolver,
)

pytestmark = pytest.mark.unit

SERVICES = OrgUnitPath("fr/services")
COMPTA = OrgUnitPath("fr/services/compta")
MAPPINGS = (GroupMapping("SERVICES", SERVICES), GroupMapping("COMPTA", COMPTA))
EXPORT = DirectoryExport(
    (DirectoryUser("u1", "alice@exemple.test", True),),
    (DirectoryGroup("g1", "SERVICES", ("u1",)), DirectoryGroup("g2", "COMPTA", ("u1",))),
)
POLICIES = FixedMergePolicyProvider(MergePolicy({}))


def _pack(fr: dict[str, object] | None = None) -> InMemoryPackSource:
    return InMemoryPackSource(
        {},
        {"budgets": {"llm_monthly_eur": 1000}},
        {"fr": fr, "fr/services": None},
        mappings=MAPPINGS,
    )


class _UnreadablePack(InMemoryPackSource):
    def directory_mappings(self) -> tuple[GroupMapping, ...]:
        raise PackUnreadableError("directory.yaml : illisible")


# Import de l'annuaire


def test_accepted_import_is_audited_with_counts_only() -> None:
    audit, tracer = RecordingAuditTrail(), RecordingTracer()

    ImportDirectory(_pack(), InMemoryDirectoryRepository(), audit, tracer).execute(
        InMemoryDirectorySource(EXPORT)
    )

    assert audit.calls == [
        Recorded(
            "directory.import",
            "",
            "accepte",
            {
                "uo": 3,
                "utilisateurs": 1,
                "inactifs": 0,
                "sans_groupe": 0,
                "groupes_imbriques": 0,
                "modifie": 1,
            },
        )
    ]
    assert tracer.spans == [("directory.import", "", "ok")]


def test_refused_import_is_audited_and_traced_as_a_failure() -> None:
    broken = DirectoryExport((), (DirectoryGroup("g1", "SERVICES", ("inconnu",)),))
    audit, tracer = RecordingAuditTrail(), RecordingTracer()

    with pytest.raises(DirectoryImportError):
        ImportDirectory(_pack(), InMemoryDirectoryRepository(), audit, tracer).execute(
            InMemoryDirectorySource(broken)
        )

    # Membre inconnu dans g1, groupe COMPTA associé mais absent de l'export.
    assert audit.calls == [Recorded("directory.import", "", "refuse", {"erreurs": 2})]
    assert tracer.spans == [("directory.import", "", "erreur")]


def test_import_with_an_unreadable_pack_is_audited_as_refused() -> None:
    audit = RecordingAuditTrail()
    pack = _UnreadablePack({}, {}, {})

    with pytest.raises(PackUnreadableError):
        ImportDirectory(pack, InMemoryDirectoryRepository(), audit).execute(
            InMemoryDirectorySource(EXPORT)
        )

    assert [c.outcome for c in audit.calls] == ["refuse"]


def test_import_fails_when_the_audit_cannot_be_written() -> None:
    audit = RecordingAuditTrail(failure=AuditUnavailableError("journal plein"))

    with pytest.raises(AuditUnavailableError):
        ImportDirectory(_pack(), InMemoryDirectoryRepository(), audit).execute(
            InMemoryDirectorySource(EXPORT)
        )


# Consultation d'un membre


def _queries(audit: RecordingAuditTrail, tracer: RecordingTracer) -> DirectoryQueries:
    directory = build_directory(EXPORT, MAPPINGS).directory
    return DirectoryQueries(InMemoryDirectoryRepository(directory), audit, tracer)


def test_member_lookup_is_audited_with_the_home_unit_never_the_user_name() -> None:
    audit, tracer = RecordingAuditTrail(), RecordingTracer()

    _queries(audit, tracer).member("alice@exemple.test")

    assert audit.calls == [Recorded("directory.member.read", "fr/services/compta", "trouve", {})]
    assert tracer.spans == [("directory.member.read", "", "ok")]


def test_unknown_member_lookup_is_audited_too() -> None:
    audit, tracer = RecordingAuditTrail(), RecordingTracer()

    with pytest.raises(UnknownMemberError):
        _queries(audit, tracer).member("mallory@exemple.test")

    assert audit.calls == [Recorded("directory.member.read", "", "inconnu", {})]


def test_lookup_without_directory_reads_nothing_and_audits_nothing() -> None:
    audit = RecordingAuditTrail()

    with pytest.raises(DirectoryNotImportedError):
        DirectoryQueries(InMemoryDirectoryRepository(), audit).member("alice@exemple.test")

    assert audit.calls == []


def test_member_is_not_returned_when_the_audit_fails() -> None:
    audit = RecordingAuditTrail(failure=AuditUnavailableError("journal plein"))

    with pytest.raises(AuditUnavailableError):
        _queries(audit, RecordingTracer()).member("alice@exemple.test")


# Résolution des secrets


def _runtime(
    fr: dict[str, object],
    secrets: dict[str, str],
    audit: RecordingAuditTrail,
    tracer: RecordingTracer | None = None,
) -> ResolveRuntimeConfiguration:
    tracer = tracer or RecordingTracer()
    resolve = ResolveEffectiveConfiguration(_pack(fr), POLICIES, tracer=tracer)
    return ResolveRuntimeConfiguration(resolve, InMemorySecretResolver(secrets), audit, tracer)


def test_secret_resolution_is_audited_with_a_count_and_no_reference() -> None:
    audit, tracer = RecordingAuditTrail(), RecordingTracer()
    secrets = {"env://ODOO_URL": "s3cr3t"}
    runtime = _runtime({"erp": {"endpoint": "env://ODOO_URL"}}, secrets, audit, tracer)

    runtime.execute(OrgUnitPath("fr"))

    assert audit.calls == [Recorded("pack.secrets.resolve", "fr", "accepte", {"secrets": 1})]
    assert tracer.spans == [
        ("pack.resolve", "fr", "ok"),
        ("pack.secrets.resolve", "fr", "ok"),
    ]


def test_missing_secret_is_audited_as_refused() -> None:
    audit = RecordingAuditTrail()

    with pytest.raises(MissingSecretsError):
        _runtime({"erp": {"endpoint": "env://ABSENT"}}, {}, audit).execute(OrgUnitPath("fr"))

    assert audit.calls == [Recorded("pack.secrets.resolve", "fr", "refuse", {})]


def test_no_secret_is_returned_when_the_audit_fails() -> None:
    audit = RecordingAuditTrail(failure=AuditUnavailableError("journal plein"))
    runtime = _runtime({"erp": {"endpoint": "env://ODOO_URL"}}, {"env://ODOO_URL": "s3cr3t"}, audit)

    with pytest.raises(AuditUnavailableError):
        runtime.execute(OrgUnitPath("fr"))


# Traces sans audit


def test_validation_is_traced_at_group_level() -> None:
    tracer = RecordingTracer()

    ValidatePack(_pack(), POLICIES, FixedPackSchema(), tracer=tracer).execute()

    assert tracer.spans == [("pack.validate", "", "ok")]


def test_use_cases_trace_nothing_by_default() -> None:
    with NO_TRACING.span("pack.resolve", "fr"):
        assert ResolveEffectiveConfiguration(_pack(), POLICIES).execute(OrgUnitPath("fr"))

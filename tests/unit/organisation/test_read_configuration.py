"""Lecture de la configuration effective par un membre de l'annuaire : son UO et ses
descendantes seulement ; tout refus est audité."""

from __future__ import annotations

import pytest

from intendant.organisation.application.configuration import (
    READ_ACTION,
    ReadEffectiveConfiguration,
    ResolveEffectiveConfiguration,
)
from intendant.organisation.application.errors import AccessDeniedError
from intendant.organisation.domain.directory import Directory, Member
from intendant.organisation.domain.org_unit import OrgUnitPath
from tests.builders.configuration import policy
from tests.fakes.audit import Recorded, RecordingAuditTrail
from tests.fakes.pack import (
    FixedMergePolicyProvider,
    InMemoryDirectoryRepository,
    InMemoryPackSource,
)

pytestmark = pytest.mark.unit

FR = OrgUnitPath("fr")
FR_SERVICES = OrgUnitPath("fr/services")
DE = OrgUnitPath("de")
DIRECTORY = Directory(
    (DE, FR, FR_SERVICES),
    (Member("1", "bruno@exemple.test", (FR,), FR), Member("2", "clara@exemple.test", (DE,), DE)),
)


def _reader(
    directory: Directory | None = DIRECTORY,
) -> tuple[ReadEffectiveConfiguration, RecordingAuditTrail]:
    pack = InMemoryPackSource(
        {}, {"locale": {"language": "fr"}}, {"fr": {}, "fr/services": {}, "de": {}}
    )
    resolve = ResolveEffectiveConfiguration(
        pack, FixedMergePolicyProvider(policy()), InMemoryDirectoryRepository(directory)
    )
    audit = RecordingAuditTrail()
    return ReadEffectiveConfiguration(resolve, InMemoryDirectoryRepository(directory), audit), audit


def test_member_reads_its_unit_and_descendants_without_audit_noise() -> None:
    reader, audit = _reader()

    assert reader.readable_units("bruno@exemple.test") == (FR, FR_SERVICES)
    resolution = reader.execute("bruno@exemple.test", FR_SERVICES)

    assert resolution.configuration.value("locale.language") == "fr"
    assert audit.calls == []


@pytest.mark.parametrize(
    ("user", "unit"),
    [
        ("bruno@exemple.test", DE),
        ("clara@exemple.test", FR_SERVICES),
        ("inconnu@exemple.test", FR),
        ("bruno@exemple.test", OrgUnitPath("")),
        ("bruno@exemple.test", OrgUnitPath("fr/inexistante")),
    ],
)
def test_reading_outside_ones_units_is_refused_and_audited(user: str, unit: OrgUnitPath) -> None:
    reader, audit = _reader()

    with pytest.raises(AccessDeniedError):
        reader.execute(user, unit)

    assert audit.calls == [Recorded(READ_ACTION, unit.value, "refuse", {})]


def test_without_imported_directory_nobody_reads() -> None:
    reader, _ = _reader(None)

    assert reader.readable_units("bruno@exemple.test") == ()
    with pytest.raises(AccessDeniedError, match="annuaire"):
        reader.execute("bruno@exemple.test", FR)

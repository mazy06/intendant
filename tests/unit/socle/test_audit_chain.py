"""Domaine de l'audit : événements chaînés par hash et vérification de la chaîne."""

from __future__ import annotations

import dataclasses
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from intendant.socle.audit.domain.journal import (
    GENESIS_HASH,
    AuditEntry,
    AuditEvent,
    CorruptRecord,
    InvalidAuditEntryError,
    next_event,
    verify_chain,
)

pytestmark = pytest.mark.unit

T0 = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)


def _entry(org_unit: str = "exemple-france", action: str = "directory.import") -> AuditEntry:
    return AuditEntry(
        actor="local:conformite",
        org_unit=org_unit,
        product="socle",
        action=action,
        outcome="accepte",
        details=(("utilisateurs", 3),),
    )


def _chain(length: int) -> list[AuditEvent]:
    events: list[AuditEvent] = []
    for i in range(length):
        previous = events[-1] if events else None
        events.append(next_event(previous, _entry(), T0 + timedelta(seconds=i)))
    return events


def test_first_event_points_to_genesis_and_numbers_from_one() -> None:
    event = next_event(None, _entry(), T0)

    assert event.sequence == 1
    assert event.previous_hash == GENESIS_HASH
    assert event.hash == event.computed_hash()
    assert len(event.hash) == 64


def test_next_event_carries_the_hash_of_the_previous_one() -> None:
    first, second = _chain(2)

    assert second.sequence == 2
    assert second.previous_hash == first.hash
    assert second.hash != first.hash


def test_hash_covers_every_field() -> None:
    event = next_event(None, _entry(), T0)
    changes = {
        "sequence": 2,
        "timestamp": T0 + timedelta(microseconds=1),
        "actor": "local:autre",
        "org_unit": "exemple-belgique",
        "product": "documents",
        "action": "pack.secrets.resolve",
        "outcome": "refuse",
        "details": (("utilisateurs", 4),),
        "previous_hash": "f" * 64,
        "resource": "claude-sonnet-5-5",
    }
    for name, value in changes.items():
        assert dataclasses.replace(event, **{name: value}).computed_hash() != event.hash, name


def test_timestamp_must_be_utc() -> None:
    with pytest.raises(InvalidAuditEntryError, match="UTC"):
        next_event(None, _entry(), datetime(2026, 12, 10, 9, 0))  # noqa: DTZ001 (cas testé)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("actor", "alice.martin@exemple-industries.test"),
        ("actor", ""),
        ("actor", "Alice Martin"),
        ("org_unit", "Exemple France"),
        ("org_unit", "../secret"),
        ("product", "socle@x"),
        ("action", "Import annuaire de alice"),
        ("outcome", "refusé : alice inconnue"),
    ],
)
def test_free_text_and_personal_data_are_rejected(field: str, value: str) -> None:
    """Seuls des identifiants techniques entrent dans le journal : pas d'e-mail ni de phrase."""
    with pytest.raises(InvalidAuditEntryError, match=field):
        dataclasses.replace(_entry(), **{field: value})


def test_details_are_counts_with_technical_keys_only() -> None:
    with pytest.raises(InvalidAuditEntryError, match="details"):
        AuditEntry("local:x", "", "socle", "directory.import", "accepte", (("Nom Prénom", 1),))
    with pytest.raises(InvalidAuditEntryError, match="details"):
        AuditEntry("local:x", "", "socle", "directory.import", "accepte", (("n", -1),))


def test_group_level_event_uses_the_empty_org_unit() -> None:
    assert next_event(None, _entry(org_unit=""), T0).org_unit == ""


def test_intact_chain_is_reported_with_its_head() -> None:
    events = _chain(3)

    report = verify_chain(events)

    assert report.intact
    assert report.count == 3
    assert report.head == events[-1]
    assert report.problems == ()


def test_empty_chain_is_intact_without_head() -> None:
    report = verify_chain([])

    assert report.intact
    assert report.head is None


def test_modified_event_is_detected() -> None:
    events = _chain(3)
    events[1] = dataclasses.replace(events[1], org_unit="exemple-belgique")

    report = verify_chain(events)

    assert not report.intact
    assert "événement n°2 : contenu modifié" in report.problems[0]


def test_deleted_event_is_detected() -> None:
    events = _chain(3)
    del events[1]

    problems = verify_chain(events).problems

    assert any("n°3" in p and "attendu n°2" in p for p in problems)


def test_inserted_event_is_detected_even_with_a_valid_hash() -> None:
    events = _chain(3)
    forged = next_event(events[0], _entry(action="pack.secrets.resolve"), T0)
    events.insert(1, forged)

    assert not verify_chain(events).intact


def test_rewritten_tail_is_detected_only_with_an_anchor() -> None:
    """Réécrire toute la fin de la chaîne la garde cohérente : seule une ancre externe le voit."""
    events = _chain(3)
    anchor = events[-1].hash
    rewritten = events[:1]
    for _ in range(2):
        rewritten.append(next_event(rewritten[-1], _entry(org_unit="exemple-belgique"), T0))

    assert verify_chain(rewritten).intact
    report = verify_chain(rewritten, anchor=anchor)
    assert not report.intact
    assert "tête notée absente" in report.problems[-1]


def test_truncated_chain_is_detected_with_the_noted_head() -> None:
    events = _chain(3)

    assert not verify_chain(events[:2], anchor=events[-1].hash).intact
    assert verify_chain(events, anchor=events[1].hash).intact


def test_corrupt_record_is_reported_and_breaks_the_chain() -> None:
    events: list[AuditEvent | CorruptRecord] = list(_chain(3))
    events[1] = CorruptRecord(line=2, reason="JSON invalide")

    problems = verify_chain(events).problems

    assert problems[0] == "ligne 2 : JSON invalide"
    assert len(problems) == 1


@given(st.integers(min_value=0, max_value=7), st.integers(min_value=1, max_value=8))
def test_any_single_deletion_is_detected(index: int, length: int) -> None:
    events = _chain(length)
    anchor = events[-1].hash
    del events[min(index, length - 1)]

    assert not verify_chain(events, anchor=anchor).intact


def test_resource_is_hashed_only_when_set_so_older_events_keep_their_hash() -> None:
    event = next_event(None, _entry(), T0)

    assert "resource" not in event.canonical()
    with_model = next_event(None, dataclasses.replace(_entry(), resource="local/modele-de"), T0)
    assert with_model.canonical()["resource"] == "local/modele-de"
    assert with_model.hash != event.hash


def test_resource_must_be_an_identifier() -> None:
    with pytest.raises(InvalidAuditEntryError, match="resource"):
        dataclasses.replace(_entry(), resource="Modèle d'Alice")

"""Journal d'audit : événements en ajout seul, chaînés par le hash de l'événement précédent.

Un événement ne contient que des identifiants techniques (acteur, UO, produit, action,
résultat) et des compteurs : ni texte libre, ni donnée personnelle, ni secret. Le hash
SHA-256 couvre tous les champs, `previous_hash` compris : modifier, supprimer ou insérer un
événement rompt la chaîne. Réécrire toute la fin de la chaîne la garde cohérente ; seule une
tête notée ailleurs (SIEM, ticket) le révèle, d'où l'`anchor` de `verify_chain`.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

GENESIS_HASH = "0" * 64

# Identifiant d'acteur : `local:<compte>`, `oidc:<sujet>`, `service:<nom>`. Pas de « @ » ni
# d'espace : une adresse e-mail ou un nom complet n'est pas un identifiant d'audit.
_ACTOR = re.compile(r"[a-z][a-z0-9-]*:[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_ORG_UNIT = re.compile(r"(?:[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*)*)?")
_TOKEN = re.compile(r"[a-z][a-z0-9_]*")
_ACTION = re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+")
_HASH = re.compile(r"[0-9a-f]{64}")
# Ressource visée : identifiant technique, éventuellement préfixé (`local/modele-x`).
_RESOURCE = re.compile(r"(?:[a-z0-9][a-z0-9._-]*(?:/[a-z0-9][a-z0-9._-]*)*)?")


class InvalidAuditEntryError(ValueError):
    """Champ d'audit hors format : refusé plutôt que d'écrire du texte libre au journal."""


@dataclass(frozen=True, slots=True)
class AuditEntry:
    """Ce qu'un cas d'usage déclare : qui, pour quelle UO et quel produit, quoi, avec quel effet.

    `org_unit` vide : le groupe. `details` : compteurs nommés, par exemple `(("utilisateurs", 3),)`.
    `resource` : ce sur quoi porte l'action (un modèle, par exemple), vide si sans objet.
    """

    actor: str
    org_unit: str
    product: str
    action: str
    outcome: str
    details: tuple[tuple[str, int], ...] = ()
    resource: str = ""

    def __post_init__(self) -> None:
        _check("resource", self.resource, _RESOURCE)
        _check("actor", self.actor, _ACTOR)
        _check("org_unit", self.org_unit, _ORG_UNIT)
        _check("product", self.product, _TOKEN)
        _check("action", self.action, _ACTION)
        _check("outcome", self.outcome, _TOKEN)
        for key, count in self.details:
            if not _TOKEN.fullmatch(key) or isinstance(count, bool) or count < 0:
                raise InvalidAuditEntryError("details : compteurs nommés en [a-z0-9_] uniquement")


@dataclass(frozen=True, slots=True)
class AuditEvent:
    sequence: int
    timestamp: datetime
    actor: str
    org_unit: str
    product: str
    action: str
    outcome: str
    details: tuple[tuple[str, int], ...]
    previous_hash: str
    hash: str
    resource: str = ""

    def __post_init__(self) -> None:
        AuditEntry(
            self.actor,
            self.org_unit,
            self.product,
            self.action,
            self.outcome,
            self.details,
            self.resource,
        )
        if self.timestamp.utcoffset() != timedelta(0):
            raise InvalidAuditEntryError("timestamp : horodatage UTC attendu")
        if type(self.sequence) is not int or self.sequence < 1:
            raise InvalidAuditEntryError("sequence : numéro à partir de 1")
        _check("previous_hash", self.previous_hash, _HASH)
        _check("hash", self.hash, _HASH)

    def canonical(self) -> dict[str, object]:
        """Champs hachés, dans une forme stable : c'est aussi la forme écrite au journal.

        `resource` n'y figure que s'il est renseigné : les événements écrits avant son
        introduction gardent le même hash.
        """
        canonical: dict[str, object] = {
            "sequence": self.sequence,
            "timestamp": self.timestamp.astimezone(UTC).isoformat(timespec="microseconds"),
            "actor": self.actor,
            "org_unit": self.org_unit,
            "product": self.product,
            "action": self.action,
            "outcome": self.outcome,
            "details": dict(self.details),
            "previous_hash": self.previous_hash,
        }
        if self.resource:
            canonical["resource"] = self.resource
        return canonical

    def computed_hash(self) -> str:
        payload = json.dumps(self.canonical(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class CorruptRecord:
    """Ligne du journal illisible : la raison ne recopie jamais son contenu."""

    line: int
    reason: str


@dataclass(frozen=True, slots=True)
class ChainReport:
    count: int
    head: AuditEvent | None
    problems: tuple[str, ...]

    @property
    def intact(self) -> bool:
        return not self.problems


def next_event(previous: AuditEvent | None, entry: AuditEntry, at: datetime) -> AuditEvent:
    """Événement suivant de la chaîne : numéro suivant, hash du précédent, hash calculé."""
    draft = AuditEvent(
        sequence=1 if previous is None else previous.sequence + 1,
        timestamp=at,
        actor=entry.actor,
        org_unit=entry.org_unit,
        product=entry.product,
        action=entry.action,
        outcome=entry.outcome,
        details=tuple(sorted(entry.details)),
        previous_hash=GENESIS_HASH if previous is None else previous.hash,
        hash=GENESIS_HASH,
        resource=entry.resource,
    )
    return replace(draft, hash=draft.computed_hash())


def verify_chain(
    records: Iterable[AuditEvent | CorruptRecord], anchor: str | None = None
) -> ChainReport:
    """Vérifie la chaîne d'un bout à l'autre, en un passage : O(n) en temps, O(1) en mémoire.

    `anchor` : hash d'une tête notée hors du journal ; elle doit encore figurer dans la chaîne.
    """
    problems: list[str] = []
    expected_sequence, expected_previous = 1, GENESIS_HASH
    head: AuditEvent | None = None
    count = 0
    anchor_seen = anchor is None
    for record in records:
        count += 1
        if isinstance(record, CorruptRecord):
            problems.append(f"ligne {record.line} : {record.reason}")
            expected_sequence, expected_previous = expected_sequence + 1, ""
            continue
        problems.extend(_link_problems(record, expected_sequence, expected_previous))
        anchor_seen = anchor_seen or record.hash == anchor
        expected_sequence, expected_previous = record.sequence + 1, record.hash
        head = record
    if not anchor_seen:
        problems.append("tête notée absente : événements supprimés ou chaîne réécrite")
    return ChainReport(count=count, head=head, problems=tuple(problems))


def _link_problems(event: AuditEvent, sequence: int, previous: str) -> list[str]:
    """`previous` vide : l'enregistrement précédent est illisible, le lien n'est pas vérifiable."""
    found = []
    if event.hash != event.computed_hash():
        found.append(f"événement n°{event.sequence} : contenu modifié (hash invalide)")
    if event.sequence != sequence:
        found.append(
            f"événement n°{event.sequence} : attendu n°{sequence} (événement supprimé ou inséré)"
        )
    elif previous and event.previous_hash != previous:
        found.append(
            f"événement n°{event.sequence} : chaînage rompu (précédent supprimé, inséré ou modifié)"
        )
    return found


def _check(name: str, value: object, pattern: re.Pattern[str]) -> None:
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise InvalidAuditEntryError(f"{name} : identifiant technique attendu")

"""Registre des coûts LLM en JSON Lines : un fichier par mois, ajout seul, verrou exclusif.

Ligne `reservation` (UO, produit, acteur, montant estimé) écrite avant l'appel, ligne
`settlement` (coût réel) après. Une réservation jamais soldée (processus interrompu) reste
comptée à son estimation : l'erreur va dans le sens du budget.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import uuid
from collections.abc import Iterator, Mapping
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import BinaryIO

from intendant.socle.llm.domain.gateway import LlmError, UnitLlmPolicy, check_budgets

_MONTH = re.compile(r"\d{4}-\d{2}")
_FLAGS = os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW


class LedgerError(LlmError):
    """Registre des coûts illisible ou non inscriptible : aucun appel ne part sans lui."""


class JsonlCostLedger:
    """`folder/couts-AAAA-MM.jsonl`, droits 0600, dossier exclu de Git par son `.gitignore`."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def reserve(
        self, policy: UnitLlmPolicy, product: str, actor: str, amount: Decimal, at: datetime
    ) -> str:
        month = at.strftime("%Y-%m")
        reservation = f"{month}:{uuid.uuid4().hex}"
        with self._locked(month) as stream:
            check_budgets(policy, _totals(_lines(stream)), amount)
            _append(
                stream,
                {
                    "type": "reservation",
                    "id": reservation,
                    "org_unit": policy.org_unit,
                    "product": product,
                    "actor": actor,
                    "amount": str(amount),
                    "at": at.isoformat(),
                },
            )
        return reservation

    def settle(self, reservation: str, amount: Decimal) -> None:
        month = reservation.split(":", 1)[0]
        with self._locked(month) as stream:
            _append(stream, {"type": "settlement", "id": reservation, "amount": str(amount)})

    def spent(self, month: str) -> Mapping[str, Decimal]:
        path = self._path(month)
        try:
            with path.open("rb") as stream:
                return _totals(_lines(stream))
        except FileNotFoundError:
            return {}

    def _path(self, month: str) -> Path:
        if not _MONTH.fullmatch(month):
            raise LedgerError(f"mois invalide : {month!r} (AAAA-MM attendu)")
        return self._folder / f"couts-{month}.jsonl"

    def _locked(self, month: str) -> _Locked:
        path = self._path(month)
        try:
            self._folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            ignore = self._folder / ".gitignore"
            if not ignore.exists():
                ignore.write_text("*\n", encoding="utf-8")
            descriptor = os.open(path, _FLAGS, 0o600)
        except OSError as error:
            raise LedgerError(f"{path.name} : registre des coûts non inscriptible") from error
        return _Locked(os.fdopen(descriptor, "r+b"))


class _Locked:
    def __init__(self, stream: BinaryIO) -> None:
        self._stream = stream

    def __enter__(self) -> BinaryIO:
        fcntl.flock(self._stream.fileno(), fcntl.LOCK_EX)
        self._stream.seek(0)
        return self._stream

    def __exit__(self, *_: object) -> None:
        self._stream.close()


def _append(stream: BinaryIO, document: dict[str, str]) -> None:
    stream.write((json.dumps(document, sort_keys=True) + "\n").encode("utf-8"))
    stream.flush()
    os.fsync(stream.fileno())


def _lines(stream: BinaryIO) -> Iterator[dict[str, str]]:
    for number, raw in enumerate(stream, start=1):
        try:
            document = json.loads(raw)
        except ValueError:
            raise LedgerError(f"registre des coûts illisible, ligne {number}") from None
        if not isinstance(document, dict):
            raise LedgerError(f"registre des coûts illisible, ligne {number}")
        yield document


def _totals(lines: Iterator[dict[str, str]]) -> dict[str, Decimal]:
    """Montant courant de chaque réservation, soldée ou non, cumulé par UO. O(n) lignes."""
    units: dict[str, str] = {}
    amounts: dict[str, Decimal] = {}
    try:
        for line in lines:
            if line["type"] == "reservation":
                units[line["id"]] = line["org_unit"]
            amounts[line["id"]] = Decimal(line["amount"])
    except (KeyError, ArithmeticError) as error:
        raise LedgerError("registre des coûts hors format") from error
    totals: dict[str, Decimal] = {}
    for reservation, unit in units.items():
        totals[unit] = totals.get(unit, Decimal(0)) + amounts[reservation]
    return totals

"""Export local atomique par pièce, hors Git."""

from __future__ import annotations

import csv
import os
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile

from intendant.documents.domain.draft import DraftError, SupplierDraft


@dataclass(frozen=True, slots=True)
class DraftCsv:
    root: Path

    def save(self, unit: str, draft: SupplierDraft) -> str:
        folder = self.root / unit
        name = f"{draft.key}.csv"
        try:
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            with NamedTemporaryFile(mode="w", dir=folder, newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(
                    ("numero", "tva_fournisseur", "date", "echeance", "ht", "tva", "ttc", "devise")
                )
                writer.writerow(
                    (
                        _text(draft.number),
                        draft.vat,
                        draft.day,
                        draft.due,
                        draft.net,
                        draft.tax,
                        draft.gross,
                        "EUR",
                    )
                )
                file.flush()
                os.fsync(file.fileno())
                with suppress(FileExistsError):
                    os.link(file.name, folder / name)
        except OSError:
            raise DraftError("export_indisponible") from None
        return name


def _text(value: str) -> str:
    return (
        "'" + value
        if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n"))
        else value
    )

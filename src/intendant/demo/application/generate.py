"""Cas d'usage : générer le groupe fictif d'un profil."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from intendant.demo.application.ports import DatasetWriter, DocumentRenderer
from intendant.demo.domain.documents import BusinessDocument
from intendant.demo.domain.generator import generate
from intendant.demo.domain.profiles import profile


class OutputNotOwnedError(Exception):
    """Le dossier de sortie contient des fichiers que le générateur n'a pas produits."""


@dataclass(frozen=True)
class GenerationReport:
    profile: str
    seed: int
    users: int
    suppliers: int
    customers: int
    products: int
    documents: int
    defects: int


class GenerateDemoGroup:
    def __init__(self, writer: DatasetWriter, renderer: DocumentRenderer) -> None:
        self._writer = writer
        self._renderer = renderer

    def execute(
        self,
        profile_name: str,
        seed: int,
        out: Path,
        defects: Mapping[str, object] | None = None,
    ) -> GenerationReport:
        """`defects` surcharge les proportions de défauts du profil (`{"scan": 20}`).

        Lève `UnknownProfileError`, `InvalidDefectRatesError` ou `OutputNotOwnedError` sans
        rien écrire."""
        chosen = profile(profile_name)
        dataset = generate(chosen, seed, chosen.defects.merged(defects or {}))
        documents = [
            rendered
            for group in _by_file(dataset.documents)
            for rendered in self._renderer.render(group)
        ]
        self._writer.write(dataset, documents, out)
        return GenerationReport(
            profile=dataset.profile,
            seed=seed,
            users=len(dataset.users),
            suppliers=len(dataset.suppliers),
            customers=len(dataset.customers),
            products=len(dataset.products),
            documents=len(documents),
            defects=sum(1 for d in dataset.documents if d.defect),
        )


def _by_file(documents: tuple[BusinessDocument, ...]) -> list[list[BusinessDocument]]:
    """Documents regroupés par fichier PDF, dans l'ordre de leur première apparition."""
    files: dict[str, list[BusinessDocument]] = {}
    for document in documents:
        files.setdefault(document.path("pdf"), []).append(document)
    return list(files.values())

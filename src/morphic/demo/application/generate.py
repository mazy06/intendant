"""Cas d'usage : générer le groupe fictif d'un profil."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from morphic.demo.application.ports import DatasetWriter, DocumentRenderer
from morphic.demo.domain.generator import generate
from morphic.demo.domain.profiles import profile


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


class GenerateDemoGroup:
    def __init__(self, writer: DatasetWriter, renderer: DocumentRenderer) -> None:
        self._writer = writer
        self._renderer = renderer

    def execute(self, profile_name: str, seed: int, out: Path) -> GenerationReport:
        """Lève `UnknownProfileError` ou `OutputNotOwnedError` sans rien écrire."""
        dataset = generate(profile(profile_name), seed)
        documents = [
            self._renderer.render(document)
            for purchase in dataset.purchases
            for document in purchase.documents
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
        )

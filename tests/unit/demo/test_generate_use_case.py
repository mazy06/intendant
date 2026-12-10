"""Cas d'usage de génération avec de faux adaptateurs : chaque document est rendu et écrit."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from morphic.demo.domain.documents import BusinessDocument, RenderedDocument
from morphic.demo.domain.model import DemoDataset
from morphic.demo.public import GenerateDemoGroup, UnknownProfileError

pytestmark = pytest.mark.unit


class FakeRenderer:
    def __init__(self) -> None:
        self.rendered: list[str] = []

    def render(self, document: BusinessDocument) -> RenderedDocument:
        self.rendered.append(document.path("pdf"))
        return RenderedDocument(document, b"%PDF", ())


class FakeWriter:
    def __init__(self) -> None:
        self.calls: list[tuple[DemoDataset, Sequence[RenderedDocument], Path]] = []

    def write(self, dataset: DemoDataset, documents: Sequence[RenderedDocument], out: Path) -> None:
        self.calls.append((dataset, documents, out))


def test_every_purchase_document_is_rendered_then_written_once() -> None:
    renderer, writer = FakeRenderer(), FakeWriter()

    report = GenerateDemoGroup(writer, renderer).execute("petite-pme", 7, Path("sortie"))

    [(dataset, documents, out)] = writer.calls
    expected = [d.path("pdf") for p in dataset.purchases for d in p.documents]
    assert renderer.rendered == expected
    assert [r.document.path("pdf") for r in documents] == expected
    assert out == Path("sortie")
    assert report.documents == len(expected)


def test_unknown_profile_renders_and_writes_nothing() -> None:
    renderer, writer = FakeRenderer(), FakeWriter()

    with pytest.raises(UnknownProfileError):
        GenerateDemoGroup(writer, renderer).execute("geant", 7, Path("sortie"))
    assert renderer.rendered == []
    assert writer.calls == []

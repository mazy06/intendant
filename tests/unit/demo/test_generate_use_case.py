"""Cas d'usage de génération avec de faux adaptateurs : chaque document est rendu et écrit."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from intendant.demo.domain.documents import BusinessDocument, RenderedDocument
from intendant.demo.domain.model import DemoDataset
from intendant.demo.public import (
    DefectKind,
    GenerateDemoGroup,
    InvalidDefectRatesError,
    UnknownProfileError,
)

pytestmark = pytest.mark.unit


class FakeRenderer:
    def __init__(self) -> None:
        self.rendered: list[str] = []

    def render(self, documents: Sequence[BusinessDocument]) -> tuple[RenderedDocument, ...]:
        self.rendered.append(documents[0].path("pdf"))
        return tuple(RenderedDocument(document, b"%PDF", ()) for document in documents)


class FakeWriter:
    def __init__(self) -> None:
        self.calls: list[tuple[DemoDataset, Sequence[RenderedDocument], Path]] = []

    def write(self, dataset: DemoDataset, documents: Sequence[RenderedDocument], out: Path) -> None:
        self.calls.append((dataset, documents, out))


def test_every_purchase_document_is_rendered_then_written_once() -> None:
    renderer, writer = FakeRenderer(), FakeWriter()

    report = GenerateDemoGroup(writer, renderer).execute(
        "petite-pme", 7, Path("sortie"), {"plusieurs-documents": 0}
    )

    [(dataset, documents, out)] = writer.calls
    expected = [d.path("pdf") for d in dataset.documents]
    assert renderer.rendered == expected
    assert [r.document.path("pdf") for r in documents] == expected
    assert out == Path("sortie")
    assert report.documents == len(expected)
    assert report.defects == sum(1 for d in dataset.documents if d.defect)


def test_documents_of_a_bundle_are_rendered_together_in_one_file() -> None:
    renderer, writer = FakeRenderer(), FakeWriter()

    GenerateDemoGroup(writer, renderer).execute("eti-standard", 7, Path("sortie"))

    [(dataset, documents, _out)] = writer.calls
    files = [d.path("pdf") for d in dataset.documents]
    assert renderer.rendered == list(dict.fromkeys(files))
    assert len(renderer.rendered) < len(documents) == len(dataset.documents)


def test_defect_rates_can_be_overridden_or_removed() -> None:
    writer = FakeWriter()
    generator = GenerateDemoGroup(writer, FakeRenderer())

    generator.execute("petite-pme", 7, Path("a"), {kind.value: 0 for kind in DefectKind})
    generator.execute("petite-pme", 7, Path("b"), {"scan": 50})

    clean, more_scans = (call[0] for call in writer.calls)
    assert not any(d.defect for d in clean.documents)
    assert more_scans.defect_rates is not None
    assert more_scans.defect_rates.percent(DefectKind.SCAN) == 50
    assert more_scans.defect_rates.percent(DefectKind.DUPLICATE) == 3


def test_invalid_defect_rates_render_and_write_nothing() -> None:
    renderer, writer = FakeRenderer(), FakeWriter()

    with pytest.raises(InvalidDefectRatesError, match="inconnu"):
        GenerateDemoGroup(writer, renderer).execute("petite-pme", 7, Path("s"), {"tache": 5})
    assert renderer.rendered == []
    assert writer.calls == []


def test_unknown_profile_renders_and_writes_nothing() -> None:
    renderer, writer = FakeRenderer(), FakeWriter()

    with pytest.raises(UnknownProfileError):
        GenerateDemoGroup(writer, renderer).execute("geant", 7, Path("sortie"))
    assert renderer.rendered == []
    assert writer.calls == []

"""Ingestion : type reconnu au contenu, bornes, empreinte, quota horaire, sources."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from intendant.documents.domain.ingestion import (
    MIN_USEFUL_BYTES,
    IncomingFile,
    IngestionLimits,
    InvalidSourceError,
    Mime,
    Screening,
    SourceKind,
    detect_mime,
    fingerprint,
    hour_slot,
    read_sources,
    screen,
    source_problems,
)

pytestmark = pytest.mark.unit

PDF = b"%PDF-1.7\n" + b"x" * MIN_USEFUL_BYTES
LIMITS = IngestionLimits(max_bytes=1_000_000, max_pages=50, quota_per_hour=200)


def _file(content: bytes = PDF, name: str = "facture.pdf") -> IncomingFile:
    return IncomingFile(source="depot", reference=name, name=name, content=content)


@pytest.mark.parametrize(
    ("content", "mime"),
    [
        (b"%PDF-1.4 ...", Mime.PDF),
        (b"\xef\xbb\xbf<?xml version='1.0'?><Invoice/>", Mime.XML),
        (b"  \n<?xml version='1.0'?>", Mime.XML),
        (b"<rsm:CrossIndustryInvoice>", Mime.XML),
        (b"\x89PNG\r\n\x1a\n....", Mime.PNG),
        (b"\xff\xd8\xff\xe0....", Mime.JPEG),
        (b"II*\x00....", Mime.TIFF),
        (b"MM\x00*....", Mime.TIFF),
        (b"MZ\x90\x00 executable", None),
        (b"PK\x03\x04 zip", None),
        (b"", None),
    ],
)
def test_type_is_recognised_from_the_content(content: bytes, mime: Mime | None) -> None:
    assert detect_mime(content) == mime


def test_fingerprint_is_the_sha256_of_the_content() -> None:
    assert fingerprint(b"abc") == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_an_ordinary_pdf_is_admitted() -> None:
    result = screen(_file(), LIMITS, pages=2)

    assert result == Screening.admitted(Mime.PDF)


@pytest.mark.parametrize(
    ("content", "pages", "reason"),
    [
        (b"MZ" + b"x" * MIN_USEFUL_BYTES, None, "type non admis"),
        (b"%PDF-" + b"x" * 1_000_001, 2, "taille au-delà de 1000000 octets"),
        (PDF, 51, "51 pages au-delà de 50"),
        (PDF, None, "PDF illisible"),
    ],
)
def test_files_out_of_bounds_are_refused(content: bytes, pages: int | None, reason: str) -> None:
    result = screen(_file(content), LIMITS, pages=pages)

    assert (result.verdict, result.reason) == ("refuse", reason)


def test_a_tiny_attachment_is_ignored_not_refused() -> None:
    result = screen(_file(b"\x89PNG\r\n\x1a\n" + b"x" * 100, "logo.png"), LIMITS, pages=None)

    assert (result.verdict, result.reason) == ("ignore", "trop petit pour être un document")


def test_a_small_structured_einvoice_is_admitted() -> None:
    """Non-régression S15 : une facture électronique XML pèse souvent moins de 10 Ko."""
    xml = b"<?xml version='1.0'?><rsm:CrossIndustryInvoice>" + b"x" * 3000

    assert screen(_file(xml, "facture.xml"), LIMITS, pages=None) == Screening.admitted(Mime.XML)


def test_a_small_text_pdf_is_admitted() -> None:
    """Non-régression S15 : les PDF texte du générateur pèsent environ 2,5 Ko."""
    pdf = b"%PDF-1.7\n" + b"x" * 2500

    assert screen(_file(pdf, "facture.pdf"), LIMITS, pages=1) == Screening.admitted(Mime.PDF)


def test_pages_are_only_required_for_a_pdf() -> None:
    xml = b"<?xml version='1.0'?>" + b"x" * MIN_USEFUL_BYTES

    assert screen(_file(xml, "facture.xml"), LIMITS, pages=None) == Screening.admitted(Mime.XML)


def test_hour_slot_is_the_utc_hour() -> None:
    assert hour_slot(datetime(2026, 12, 11, 9, 59, 59, tzinfo=UTC)) == "2026121109"


def test_limits_are_read_from_megabytes() -> None:
    limits = IngestionLimits.from_config(
        {"max_size_mb": 20, "max_pages": 50, "quota_per_hour": 200}
    )

    assert limits == IngestionLimits(max_bytes=20 * 1024 * 1024, max_pages=50, quota_per_hour=200)


def test_sources_are_read_and_sorted() -> None:
    sources = read_sources(
        {
            "boite": {
                "kind": "imap",
                "host": "imap.exemple.test",
                "user": "factures",
                "password": "env://IMAP_PASSWORD",
                "quota_per_hour": 50,
            },
            "depot": {"kind": "dossier", "path": "/srv/factures/fr"},
        }
    )

    assert [(s.name, s.kind, s.quota_per_hour) for s in sources] == [
        ("boite", SourceKind.IMAP, 50),
        ("depot", SourceKind.FOLDER, 100),
    ]
    assert sources[0].settings["host"] == "imap.exemple.test"


@pytest.mark.parametrize(
    ("declared", "message"),
    [
        ({"x": {"kind": "ftp"}}, "x : type de source inconnu 'ftp'"),
        ({"x": {"kind": "dossier"}}, "x : paramètre obligatoire manquant : path"),
        (
            {"x": {"kind": "imap", "host": "h"}},
            "x : paramètre obligatoire manquant : user, password",
        ),
        (
            {"x": {"kind": "imap", "host": "h", "user": "u", "password": "p", "tls": "aucun"}},
            "x : connexion IMAP chiffrée obligatoire",
        ),
    ],
)
def test_invalid_sources_are_named(declared: dict[str, object], message: str) -> None:
    with pytest.raises(InvalidSourceError, match=message):
        read_sources(declared)


def test_an_oversized_file_is_refused_from_its_declared_size_without_its_content() -> None:
    huge = IncomingFile(source="depot", reference="r", name="enorme.pdf", content=b"", size=10**9)

    result = screen(huge, LIMITS, pages=None)

    assert (result.verdict, result.code) == ("refuse", "taille")


BU = "overlays/exemple-france/bu-services.yaml"


@pytest.mark.parametrize(
    ("values", "origins", "expected"),
    [
        ({"d.path": "depot/exemple-france/bu-services"}, {"d.path": BU}, []),
        ({"d.path": "depot/exemple-france/bu-services/fr"}, {"d.path": BU}, []),
        ({"d.path": "/srv/factures"}, {"d.path": "pack.yaml"}, []),
        ({"b.host": "imap.exemple.test"}, {"b.host": "pack.yaml"}, []),
        (
            {"d.path": "depot/exemple-deutschland/bu-equipements"},
            {"d.path": BU},
            [("d.path", "dossier d'une UO : relatif, sous depot/exemple-france/bu-services/")],
        ),
        (
            {"d.path": "depot/exemple-france/bu-services/../../exemple-deutschland"},
            {"d.path": BU},
            [("d.path", "dossier d'une UO : relatif, sous depot/exemple-france/bu-services/")],
        ),
        (
            {"d.path": "/srv/factures"},
            {"d.path": "overlays/exemple-france/_entite.yaml"},
            [("d.path", "dossier d'une UO : relatif, sous depot/exemple-france/")],
        ),
        (
            {"b.host": "pirate.test", "b.password": "env://IMAP_DE"},
            {"b.host": BU, "b.password": BU},
            [
                ("b.host", "boîte IMAP réservée au groupe"),
                ("b.password", "boîte IMAP réservée au groupe"),
            ],
        ),
        ({"b.kind": "imap"}, {"b.kind": BU}, [("b.kind", "boîte IMAP réservée au groupe")]),
    ],
)
def test_a_unit_may_only_declare_a_folder_of_its_own(
    values: dict[str, object], origins: dict[str, str], expected: list[tuple[str, str]]
) -> None:
    problems = source_problems(values, origins)

    assert [(p.parameter, p.reason) for p in problems] == expected
    assert all(p.file == origins[p.parameter] for p in problems)

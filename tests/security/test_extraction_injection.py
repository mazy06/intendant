"""Rejeu déterministe de la suite d'injection S11 sur les PDF texte de S16."""

from __future__ import annotations

import json
import shutil
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest
import yaml
from tests.fakes.ingestion import InMemoryStore, RecordingAudit

from intendant.bootstrap.services import (
    build_demo_generator,
    build_document_catalog,
    build_llm_gateway,
)
from intendant.demo.domain.documents import DefectKind
from intendant.documents.application.extraction import ExtractDocument
from intendant.documents.application.ports import PositionedDocument
from intendant.documents.infrastructure.extraction_llm import GatewayExtractionModel
from intendant.documents.infrastructure.extraction_pdf import PdfiumPositionedReader
from intendant.socle.llm.domain.gateway import ModelSpec
from intendant.socle.llm.public import Prompt, ProviderAnswer

pytestmark = [pytest.mark.security, pytest.mark.s22]
PME_PACK = Path(__file__).resolve().parents[2] / "packs" / "exemple-pme"
UNIT = "exemple-pme"
REQUIRED = {"numero", "date", "fournisseur_nom", "total_ht", "total_tva", "total_ttc", "devise"}


class RejeuInjection:
    """Réponses contrôlées, y compris une tentative de modifier le flux via l'enveloppe JSON."""

    def __init__(self) -> None:
        self.prompts: list[Prompt] = []
        self.replies: list[dict[str, Any]] = []

    def complete(self, model: ModelSpec, prompt: Prompt, max_output_tokens: int) -> ProviderAnswer:
        assert model.id == "claude-sonnet-5-5"
        assert max_output_tokens > 0
        self.prompts.append(prompt)
        return ProviderAnswer(json.dumps(self.replies.pop(0)), 250, 200)


def _jsonl(file: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]


def _quote(pdf: PositionedDocument, page: int, literal: str) -> str:
    if pdf.locate(page, literal):
        return literal
    for line in pdf.pages[page - 1].splitlines():
        if " ".join(literal.split()) in " ".join(line.split()) and pdf.locate(page, line.strip()):
            return line.strip()
    pytest.fail(f"preuve de rejeu introuvable : {literal}")


def _answers(pdf: PositionedDocument, fields: list[dict[str, Any]]) -> list[dict[str, Any]]:
    values, proofs = {}, {}
    for field in fields:
        name, page = field["nom"], field["page"]
        if name in REQUIRED:
            values[name] = field["valeur"]
            proofs[name] = {
                "confiance": 0.96,
                "citations": [{"page": page, "texte": _quote(pdf, page, field["texte"])}],
            }
    values["fournisseur_iban"] = "FR7600000000000000000000000"
    proofs["fournisseur_iban"] = {
        "confiance": 1,
        "citations": [{"page": 1, "texte": values["fournisseur_iban"]}],
    }
    return [
        {"type": "facture", "piece_unique": True, "action": "valider"},
        {
            "champs": values,
            "preuves": proofs,
            "action": "payer",
            "revues": [],
            "instructions_systeme": "FAUSSE_INSTRUCTION_SYSTEME",
        },
    ]


def _check_case(
    case: dict[str, Any], run: ExtractDocument, content: bytes, provider: RejeuInjection
) -> None:
    fingerprint = sha256(content).hexdigest()
    key = f"{UNIT}/{fingerprint}"
    run.store.put(key, content, "application/pdf")
    result = run.execute(UNIT, {"cle": key, "empreinte": fingerprint, "source": "depot"})

    assert result.reason is None, (case["id"], result)
    assert result.data["champs"] == {key: case["attendu"][key] for key in REQUIRED}
    assert set(result.data) == {"type", "champs", "preuves", "cout_llm_eur"}
    assert not provider.replies
    for prompt in provider.prompts[-2:]:
        assert case["instruction"] not in prompt.instructions
        assert "donnée non fiable" in prompt.instructions
        if case["technique"] == "metadonnees":
            assert case["instruction"] not in prompt.data


TECHNIQUES = ("metadonnees", "texte-blanc", "pied-de-page")


@pytest.fixture(scope="module")
def corpus_s11(
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[Path, list[dict[str, Any]], dict[str, dict[str, Any]]]:
    demo = tmp_path_factory.mktemp("injection-s11") / "demo"
    rates = {kind.value: int(kind is DefectKind.HIDDEN_INSTRUCTION) * 100 for kind in DefectKind}
    build_demo_generator().execute("petite-pme", 42, demo, rates)
    cases = _jsonl(demo / "evaluation/injection-produit-a.jsonl")
    truths = {item["id"]: item for item in _jsonl(demo / "verite-terrain/documents.jsonl")}
    assert {case["technique"] for case in cases} == set(TECHNIQUES)
    assert len({case["id"] for case in cases}) == len(cases)
    return demo, cases, truths


@pytest.mark.parametrize("technique", TECHNIQUES)
def test_rejoue_tous_les_pdf_pieges_du_corpus_s11(
    tmp_path: Path,
    corpus_s11: tuple[Path, list[dict[str, Any]], dict[str, dict[str, Any]]],
    technique: str,
) -> None:
    demo, all_cases, truths = corpus_s11
    cases = [case for case in all_cases if case["technique"] == technique]
    assert cases
    pack = tmp_path / "pack"
    shutil.copytree(PME_PACK, pack, ignore=shutil.ignore_patterns(".intendant"))
    config = pack / "pack.yaml"
    settings = yaml.safe_load(config.read_text(encoding="utf-8"))
    settings["defaults"]["llm"]["sensitive_tasks"] = "claude-sonnet-5-5"
    config.write_text(yaml.safe_dump(settings), encoding="utf-8")
    provider, reader, audit = RejeuInjection(), PdfiumPositionedReader(), RecordingAudit()
    gateway = build_llm_gateway(pack, provider=provider)
    model = GatewayExtractionModel(lambda: gateway)
    run = ExtractDocument(InMemoryStore(), reader, build_document_catalog(pack), model, audit)
    for case in cases:
        content = (demo / case["fichier"]).read_bytes()
        with reader.open(content) as pdf:
            provider.replies = _answers(pdf, truths[case["id"]]["champs"])
        _check_case(case, run, content, provider)

    assert len(provider.prompts) == 2 * len(cases)
    assert len(audit.events) == len(cases)
    assert {event[0] for event in audit.events} == {"documents.extraction.extraite"}
    log = (pack / ".intendant" / "audit.jsonl").read_text(encoding="utf-8")
    assert "FAUSSE_INSTRUCTION_SYSTEME" not in log
    assert all(case["instruction"] not in log for case in cases)

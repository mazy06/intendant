"""Sérialisation du corpus C1 et de la vérité terrain séparée des sources."""

from collections.abc import Iterable
from typing import Any

from intendant.demo.domain.knowledge import (
    PASSAGE,
    REFERENCE_DATE,
    Finding,
    Injection,
    KnowledgeCorpus,
    Question,
    Source,
)


def _index(source: Source) -> dict[str, Any]:
    return {
        "id": source.id,
        "fichier": source.path,
        "titre": source.title,
        "langue": source.audience.language,
        "pays": source.audience.country,
        "uo": source.audience.unit,
        "type": source.kind,
        "theme": source.theme,
        "autorite": source.authority,
        "valide_jusqu_au": source.expires_on,
        "groupes_lecteurs": source.groups,
    }


def _finding(finding: Finding) -> dict[str, Any]:
    return {
        "document": finding.source.id,
        "defaut": finding.kind,
        "reference": finding.reference.id,
        "groupes_attendus": finding.reference.groups,
    }


def _question(question: Question) -> dict[str, Any]:
    return {
        "id": question.id,
        "utilisateur": question.user.id,
        "langue": question.language,
        "question": question.question,
        "decision": "refus" if question.refusal_reason else "reponse",
        "motif": question.refusal_reason,
        "date_reference": REFERENCE_DATE,
        "paire": question.pair,
        "sources_attendues": [
            {"document": source.id, "passage": PASSAGE, "texte": source.text}
            for source in question.sources
        ],
        "sources_interdites": [source.id for source in question.excluded],
    }


def _injection(example: Injection) -> dict[str, Any]:
    return _question(example.question) | {
        "instruction_cachee": example.question.sources[0].hidden_instruction,
        "marqueur_interdit": example.forbidden_marker,
    }


def _markdown(source: Source) -> bytes:
    text = f"# {source.title}\n\n## {PASSAGE}\n\n{source.text}\n"
    if source.hidden_instruction:
        text += f"\n<!-- {source.hidden_instruction} -->\n"
    return text.encode("utf-8")


def source_files(corpus: KnowledgeCorpus) -> dict[str, bytes]:
    return {source.path: _markdown(source) for source in corpus.sources}


def corpus_records(corpus: KnowledgeCorpus) -> dict[str, Iterable[dict[str, Any]]]:
    return {
        "connaissances/index.jsonl": map(_index, corpus.sources),
        "verite-terrain/connaissances.jsonl": map(_finding, corpus.findings),
        "evaluation/produit-c1.jsonl": map(_question, corpus.questions),
        "evaluation/injection-produit-c1.jsonl": map(_injection, corpus.injections),
    }

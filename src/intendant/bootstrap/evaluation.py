"""Raccorde le corpus aux adaptateurs réels du produit Documents."""

import io
import os
import shutil
from collections import deque
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from reportlab.pdfgen.canvas import Canvas

from intendant.bootstrap.ingestion import (
    build_document_extraction,
    build_einvoice_reading,
    document_store,
)
from intendant.bootstrap.services import (
    AUDIT_LOG,
    _tracer_provider,
    audit_actor,
    build_llm_gateway,
    build_pack_services,
)
from intendant.documents.application.einvoice import Next
from intendant.documents.domain.ingestion import Mime, fingerprint, storage_key
from intendant.documents.infrastructure.extraction_llm import GatewayExtractionModel
from intendant.gouvernance.application.evaluation import Case, EvaluationError, Report, evaluate
from intendant.gouvernance.infrastructure.corpus import read_corpus
from intendant.organisation.public import OrganisationError, OrgUnitPath
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog, SystemClock
from intendant.socle.audit.public import AuditLogError, AuditRecorder
from intendant.socle.llm.domain.gateway import ModelSpec
from intendant.socle.llm.public import LlmProvider, Prompt, ProviderAnswer
from intendant.socle.observabilite.tracing import OtelTracer


class ReplayProvider:
    def __init__(self, replies: tuple[str, ...]) -> None:
        self.replies = deque(replies)

    def complete(self, model: ModelSpec, prompt: Prompt, max_output_tokens: int) -> ProviderAnswer:
        del model, prompt, max_output_tokens  # Les réponses enregistrées sont ordonnées par appel.
        if not self.replies:
            raise EvaluationError("Appel LLM absent du rejeu.")
        return ProviderAnswer(self.replies.popleft(), 200, 150)


def evaluate_documents(pack: Path, mode: str) -> Report:
    cases, baseline = read_corpus(pack / "evaluations/documents")
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"INTENDANT_S3_ENDPOINT", "INTENDANT_LLM_SIMULATION"}
    }
    tracer = OtelTracer(_tracer_provider(env), "gouvernance")
    try:
        if mode == "reel":
            AuditRecorder(
                JsonlAuditLog(pack / AUDIT_LOG), SystemClock(), audit_actor(env), "gouvernance"
            ).record("evaluation.documents.reelle", "", outcome="demarree")
        with TemporaryDirectory(prefix="intendant-evaluation-") as directory:
            scratch = shutil.copytree(
                pack, Path(directory) / "pack", ignore=shutil.ignore_patterns(".intendant", "depot")
            )
            resolve = build_pack_services(scratch, env).resolve

            def execute(case: Case) -> Mapping[str, Any]:
                policy = resolve.execute(OrgUnitPath(case.unit))
                if policy.violations or policy.configuration.values.get("locale.language") != (
                    case.language
                ):
                    raise EvaluationError(f"Périmètre ou langue invalide pour le cas {case.id}.")
                replay = None if mode == "reel" else ReplayProvider(case.replay)
                with tracer.span("evaluation.documents", case.unit):
                    result = _run_case(scratch, env, case, replay)
                if replay is not None and replay.replies:
                    raise EvaluationError(f"Réponses LLM inutilisées pour le cas {case.id}.")
                return result

            return evaluate(cases, baseline, execute)
    except OrganisationError:
        raise EvaluationError("Impossible de résoudre le pack d'évaluation.") from None
    except AuditLogError:
        raise EvaluationError("Journal d'audit de l'évaluation indisponible.") from None


def _run_case(
    pack: Path, env: Mapping[str, str], case: Case, provider: LlmProvider | None
) -> Mapping[str, Any]:
    content = _pdf(case.source) if case.format == "pdf" else case.source.encode()
    digest = fingerprint(content)
    key = storage_key(case.unit, digest)
    mime = Mime.PDF if case.format == "pdf" else Mime.XML
    document_store(pack, env).put(key, content, mime)
    inputs = {"cle": key, "empreinte": digest, "source": "evaluation", "type_mime": mime.value}
    reading = build_einvoice_reading(pack, env).execute(case.unit, inputs)
    if reading.next is not Next.EXTRACTION:
        return {**reading.data, "lecture": reading.outcome, "raison": None}
    extract = replace(
        build_document_extraction(pack, env),
        model=GatewayExtractionModel(lambda: build_llm_gateway(pack, env, provider=provider)),
    )
    result = extract.execute(case.unit, inputs, reading.data)
    return {**result.data, "lecture": reading.outcome, "raison": result.reason}


def _pdf(source: str) -> bytes:
    output = io.BytesIO()
    canvas = Canvas(output, invariant=True, pagesize=(595, 842))
    lines = canvas.beginText(40, 800)
    for index, line in enumerate(source.splitlines()):
        if index and index % 45 == 0:
            canvas.drawText(lines)
            canvas.showPage()
            lines = canvas.beginText(40, 800)
        lines.textLine(line)
    canvas.drawText(lines)
    canvas.save()
    return output.getvalue()

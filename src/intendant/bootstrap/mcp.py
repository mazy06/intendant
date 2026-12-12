"""Configuration explicite de la façade MCP du produit Documents."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI
from opentelemetry.trace import NoOpTracerProvider, TracerProvider

from intendant.bootstrap.services import AUDIT_LOG
from intendant.documents.entrypoints.draft_request_service import DraftRequests
from intendant.documents.entrypoints.http import InvoiceReads
from intendant.documents.entrypoints.mcp import (
    McpAuthorization,
    McpDrafts,
    McpReads,
    build_invoices_mcp,
)
from intendant.documents.infrastructure.mcp_quota import McpReadQuota
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog, SystemClock
from intendant.socle.audit.public import AuditRecorder
from intendant.socle.identite.infrastructure.jwt_verifier import JwtTokenVerifier
from intendant.socle.identite.public import Identity
from intendant.socle.observabilite.tracing import OtelTracer

_CLIENT = re.compile(r"[a-z0-9][a-z0-9._-]{0,127}")
_LOOPBACK = {"localhost", "127.0.0.1", "::1"}


@dataclass(frozen=True, slots=True)
class _Settings:
    resource: str
    issuer: str
    jwks: str
    clients: frozenset[str]
    limit: int

    @classmethod
    def load(cls, resource: str, env: Mapping[str, str]) -> _Settings:
        url = urlsplit(resource)
        if (
            url.path != "/mcp"
            or not url.hostname
            or url.username
            or url.password
            or url.query
            or url.fragment
            or (url.scheme != "https" and (url.scheme != "http" or url.hostname not in _LOOPBACK))
        ):
            raise ValueError("INTENDANT_MCP_URL : URL canonique /mcp attendue")
        issuer = env.get("INTENDANT_OIDC_ISSUER", "").strip()
        jwks = env.get("INTENDANT_OIDC_JWKS_URL", "").strip()
        clients = frozenset(env.get("INTENDANT_MCP_CLIENTS", "").split())
        if not issuer or not jwks or not clients or not all(_CLIENT.fullmatch(c) for c in clients):
            raise ValueError("Configuration OIDC ou liste des clients MCP incomplète")
        if resource == env.get("INTENDANT_OIDC_AUDIENCE", "intendant-api").strip():
            raise ValueError("L'audience MCP doit être distincte de celle de l'API")
        limit = int(env.get("INTENDANT_MCP_READS_PER_MINUTE", "60"))
        if limit < 1:
            raise ValueError("INTENDANT_MCP_READS_PER_MINUTE doit être positif")
        return cls(resource, issuer, jwks, clients, limit)


def mount_documents_mcp(
    app: FastAPI,
    env: Mapping[str, str],
    pack: Path,
    invoices: InvoiceReads,
    requests: DraftRequests,
) -> None:
    resource = env.get("INTENDANT_MCP_URL", "").strip()
    if not resource:
        return
    settings = _Settings.load(resource, env)
    verifier = JwtTokenVerifier(
        settings.issuer,
        settings.resource,
        settings.jwks,
        env.get("INTENDANT_OIDC_USER_CLAIM", "").strip() or "email",
    )
    auth = McpAuthorization(settings.issuer, settings.resource, settings.clients, verifier)
    quota = McpReadQuota(pack / ".intendant" / "mcp-quota.sqlite", settings.limit)
    draft_limit = int(env.get("INTENDANT_MCP_DRAFTS_PER_MINUTE", "10"))
    if draft_limit < 1 or not requests.clients <= settings.clients:
        raise ValueError("Quota ou liste des clients de brouillon MCP invalide")
    draft_quota = McpReadQuota(pack / ".intendant" / "mcp-draft-quota.sqlite", draft_limit)
    mcp = build_invoices_mcp(
        auth, McpReads(invoices, quota, requests.audit), McpDrafts(requests, draft_quota)
    )
    app.router.lifespan_context = mcp.router.lifespan_context
    app.mount("/", mcp)


def documents_mcp_audit(
    pack: Path, tracer_provider: TracerProvider | None
) -> Callable[[Identity, str, str, str], None]:
    log = JsonlAuditLog(pack / AUDIT_LOG)
    tracer = OtelTracer(tracer_provider or NoOpTracerProvider(), "documents")

    def audit(user: Identity, action: str, outcome: str, unit: str) -> None:
        name = f"documents.mcp.{action}"
        with tracer.span(name, unit, attributes={"intendant.outcome": outcome}):
            AuditRecorder(log, SystemClock(), user.actor, "documents").record(
                name, unit, outcome=outcome, resource=user.client_id or ""
            )

    return audit

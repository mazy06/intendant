"""Racine de composition : câble les adaptateurs des contextes et du socle."""

from __future__ import annotations

import atexit
import functools
import getpass
import os
import re
from collections.abc import Mapping
from pathlib import Path

from opentelemetry.trace import TracerProvider

from morphic.organisation.infrastructure.audit import SocleAuditTrail
from morphic.organisation.infrastructure.directory import JsonDirectoryRepository, ScimExportReader
from morphic.organisation.infrastructure.json_schema import JsonSchemaPackChecker
from morphic.organisation.infrastructure.secrets import (
    EnvSecretResolver,
    SchemeSecretResolver,
    UnconfiguredSecretResolver,
    VaultSecretResolver,
)
from morphic.organisation.infrastructure.yaml_pack import YamlMergePolicyProvider, YamlPackSource
from morphic.organisation.public import (
    DirectoryQueries,
    DirectorySource,
    ImportDirectory,
    PackServices,
    ResolveEffectiveConfiguration,
    ResolveRuntimeConfiguration,
    ValidatePack,
)
from morphic.socle.audit.infrastructure.jsonl_log import JsonlAuditLog, SystemClock
from morphic.socle.audit.public import AuditRecorder, VerifyAuditLog
from morphic.socle.observabilite.tracing import OtelTracer, configure_tracing

_PRODUCT_DATA = Path(__file__).resolve().parents[1] / "organisation" / "infrastructure" / "data"
# État local d'un pack, exclu de Git par son propre .gitignore : annuaire et journal d'audit.
DIRECTORY_SNAPSHOT = Path(".morphic") / "annuaire.json"
AUDIT_LOG = Path(".morphic") / "audit.jsonl"
# Le contexte organisation porte les fonctions du socle : configuration et annuaire.
ORGANISATION_PRODUCT = "socle"
_LOCAL_ACCOUNT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")


def build_pack_services(
    pack_dir: Path,
    environ: Mapping[str, str] | None = None,
    tracer_provider: TracerProvider | None = None,
) -> PackServices:
    """`environ` : variables d'environnement (secrets `env://`, Vault, acteur, OpenTelemetry).

    `tracer_provider` : fournisseur de traces imposé (tests) ; sinon, celui de l'environnement.
    """
    env = os.environ if environ is None else environ
    provider = tracer_provider if tracer_provider is not None else _tracer_provider(env)
    tracer = OtelTracer(provider, product=ORGANISATION_PRODUCT)
    recorder = AuditRecorder(
        JsonlAuditLog(pack_dir / AUDIT_LOG), SystemClock(), audit_actor(env), ORGANISATION_PRODUCT
    )
    audit = SocleAuditTrail(recorder)
    pack = YamlPackSource(pack_dir, _PRODUCT_DATA / "defaults.yaml")
    policies = YamlMergePolicyProvider(_PRODUCT_DATA / "merge_policy.yaml")
    directory = JsonDirectoryRepository(pack_dir / DIRECTORY_SNAPSHOT)
    resolve = ResolveEffectiveConfiguration(pack, policies, directory, tracer)
    schema = JsonSchemaPackChecker(_PRODUCT_DATA / "schemas")
    return PackServices(
        resolve=resolve,
        validate=ValidatePack(pack, policies, schema, directory, tracer),
        runtime=ResolveRuntimeConfiguration(resolve, _secret_resolver(env), audit, tracer),
        import_directory=ImportDirectory(pack, directory, audit, tracer),
        directory=DirectoryQueries(directory, audit, tracer),
    )


def build_audit_verifier(pack_dir: Path) -> VerifyAuditLog:
    return VerifyAuditLog(JsonlAuditLog(pack_dir / AUDIT_LOG))


def build_scim_source(export_dir: Path) -> DirectorySource:
    """Export SCIM 2.0 : dossier contenant `Users.json` et `Groups.json`."""
    return ScimExportReader(export_dir)


def audit_actor(env: Mapping[str, str]) -> str:
    """Acteur des événements : `MORPHIC_ACTOR` (`oidc:<sujet>`…) ou `local:<compte système>`.

    Un `MORPHIC_ACTOR` hors format est refusé par le domaine de l'audit, à la première action.
    """
    if actor := env.get("MORPHIC_ACTOR", "").strip():
        return actor
    try:
        account = getpass.getuser()
    except OSError:  # conteneur sans entrée passwd pour l'UID courant
        account = ""
    return f"local:{account}" if _LOCAL_ACCOUNT.fullmatch(account) else "local:inconnu"


@functools.cache
def _configured_provider(endpoint_key: tuple[tuple[str, str], ...]) -> TracerProvider:
    tracing = configure_tracing(dict(endpoint_key))
    atexit.register(tracing.shutdown)
    return tracing.provider


def _tracer_provider(env: Mapping[str, str]) -> TracerProvider:
    """Un seul fournisseur par configuration : la CLI le vide à la sortie du processus."""
    keys = sorted(k for k in env if k.startswith("OTEL_"))
    return _configured_provider(tuple((k, env[k]) for k in keys))


def _secret_resolver(env: Mapping[str, str]) -> SchemeSecretResolver:
    address, token = env.get("VAULT_ADDR", ""), env.get("VAULT_TOKEN", "")
    vault = (
        VaultSecretResolver(address, token)
        if address and token
        else UnconfiguredSecretResolver("Vault non configuré (VAULT_ADDR et VAULT_TOKEN absents)")
    )
    return SchemeSecretResolver(env=EnvSecretResolver(env), vault=vault)

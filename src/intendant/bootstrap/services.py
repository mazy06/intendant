"""Racine de composition : câble les adaptateurs des contextes et du socle."""

from __future__ import annotations

import atexit
import functools
import getpass
import os
import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any

from opentelemetry.trace import TracerProvider

from intendant.demo.infrastructure.dataset_reader import JsonFilesDatasetReader
from intendant.demo.infrastructure.erpnext import ErpNextClient, ErpNextInjector
from intendant.demo.infrastructure.files import JsonFilesDatasetWriter
from intendant.demo.infrastructure.odoo import OdooClient, OdooInjector
from intendant.demo.infrastructure.rendering import PdfDocumentRenderer
from intendant.demo.public import ErpInjector, GenerateDemoGroup, InjectDemoGroup
from intendant.documents.application.drafts import DRAFT_RETRY, DRAFT_STEP
from intendant.documents.application.ingestion import (
    DOCUMENT_WORKFLOW,
    GOVERNANCE_WAIT_PREFIX,
    OPTIONAL_INPUTS,
    RECORD_STEP,
    WAIT_STEP,
    WORKFLOW_INPUTS,
)
from intendant.documents.application.supplier_index import SupplierEntry, supplier_entries
from intendant.documents.application.validation import DECISION_STEP, pending_pieces
from intendant.documents.domain.pdf_lot import LOT_AMBIGU
from intendant.documents.infrastructure.fields_schema import JsonSchemaFieldsChecker
from intendant.documents.infrastructure.pack import (
    DocumentTypesPackRule,
    IngestionSourcesPackRule,
    PackDocumentTypes,
)
from intendant.documents.infrastructure.supplier_index import Projection, SupplierIndex
from intendant.documents.public import (
    CONTROLS_REVIEW_STEP,
    CONTROLS_STEP,
    CONTROLS_WAIT_STEP,
    EINVOICE_STEP,
    EXTRACTION_STEP,
    LOT_REVIEW_STEP,
    VALIDATION_WAIT_STEP,
    DocumentTypeCatalog,
    Next,
    document_reference_matches,
)
from intendant.gouvernance.infrastructure.switches import Switches
from intendant.organisation.infrastructure.approval_policy import PackApprovalPolicy
from intendant.organisation.infrastructure.audit import SocleAuditTrail
from intendant.organisation.infrastructure.directory import (
    JsonDirectoryRepository,
    ScimExportReader,
)
from intendant.organisation.infrastructure.json_schema import JsonSchemaPackChecker
from intendant.organisation.infrastructure.llm_policy import PackLlmPolicy
from intendant.organisation.infrastructure.secrets import (
    EnvSecretResolver,
    SchemeSecretResolver,
    UnconfiguredSecretResolver,
    VaultSecretResolver,
)
from intendant.organisation.infrastructure.yaml_pack import YamlMergePolicyProvider, YamlPackSource
from intendant.organisation.public import (
    DirectoryQueries,
    DirectorySource,
    ImportDirectory,
    PackServices,
    ReadEffectiveConfiguration,
    ResolveEffectiveConfiguration,
    ResolveRuntimeConfiguration,
    ValidatePack,
)
from intendant.socle.audit.infrastructure.jsonl_log import JsonlAuditLog, SystemClock
from intendant.socle.audit.public import AuditRecorder, VerifyAuditLog
from intendant.socle.llm.infrastructure.catalog import YamlModelCatalog
from intendant.socle.llm.infrastructure.ledger import JsonlCostLedger
from intendant.socle.llm.public import (
    CompletionPausedError,
    LlmGateway,
    LlmProvider,
    MonthlySpending,
)
from intendant.socle.observabilite.tracing import OtelTracer, configure_tracing
from intendant.socle.orchestration.public import (
    GetRun,
    ResumeWorkflow,
    RunState,
    StartWorkflow,
    StepJournal,
    WorkflowServices,
)

if TYPE_CHECKING:
    from intendant.socle.orchestration.infrastructure.checkpointers import CheckpointStore
    from intendant.socle.orchestration.infrastructure.waiting_graph import ProductStep

_PRODUCT_DATA = Path(__file__).resolve().parents[1] / "organisation" / "infrastructure" / "data"
_MODEL_CATALOG = (
    Path(__file__).resolve().parents[1]
    / "socle"
    / "llm"
    / "infrastructure"
    / "data"
    / "models.yaml"
)
# État local d'un pack, exclu de Git par son propre .gitignore : annuaire et journal d'audit.
DIRECTORY_SNAPSHOT = Path(".intendant") / "annuaire.json"
AUDIT_LOG = Path(".intendant") / "audit.jsonl"
COST_LEDGER = Path(".intendant")  # un fichier `couts-AAAA-MM.jsonl` par mois
# Base des traitements de démonstration, quand `INTENDANT_DATABASE_URL` (Postgres) est absent.
WORKFLOW_STORE = Path(".intendant") / "traitements.sqlite"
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
    document_types = DocumentTypesPackRule(_document_catalog(resolve))
    return PackServices(
        resolve=resolve,
        validate=ValidatePack(
            pack,
            policies,
            schema,
            directory,
            tracer,
            rules=(document_types, IngestionSourcesPackRule()),
        ),
        runtime=ResolveRuntimeConfiguration(resolve, _secret_resolver(env), audit, tracer),
        import_directory=ImportDirectory(pack, directory, audit, tracer),
        directory=DirectoryQueries(directory, audit, tracer),
        read=ReadEffectiveConfiguration(resolve, directory, audit),
    )


def _document_catalog(resolve: ResolveEffectiveConfiguration) -> DocumentTypeCatalog:
    return DocumentTypeCatalog(PackDocumentTypes(resolve), JsonSchemaFieldsChecker())


def build_document_catalog(
    pack_dir: Path, environ: Mapping[str, str] | None = None
) -> DocumentTypeCatalog:
    """Catalogue des types de document du pack (produit A), sur sa configuration effective."""
    return _document_catalog(build_pack_services(pack_dir, environ).resolve)


def build_llm_gateway(
    pack_dir: Path,
    environ: Mapping[str, str] | None = None,
    tracer_provider: TracerProvider | None = None,
    provider: LlmProvider | None = None,
) -> LlmGateway:
    """Construit la passerelle sans contacter le fournisseur."""
    env = os.environ if environ is None else environ
    otel = tracer_provider if tracer_provider is not None else _tracer_provider(env)
    actor = audit_actor(env)
    catalog = YamlModelCatalog(_MODEL_CATALOG)
    services = build_pack_services(pack_dir, env, otel)
    switches = Switches(pack_dir)
    return LlmGateway(
        policies=PackLlmPolicy(services.resolve),
        catalog=catalog,
        provider=provider if provider is not None else _llm_provider(catalog, env),
        ledger=JsonlCostLedger(pack_dir / COST_LEDGER),
        audit=AuditRecorder(
            JsonlAuditLog(pack_dir / AUDIT_LOG), SystemClock(), actor, ORGANISATION_PRODUCT
        ),
        tracer=OtelTracer(otel, product=ORGANISATION_PRODUCT),
        clock=SystemClock(),
        actor=actor,
        paused=lambda req: (
            req.product == "documents" and switches.paused(req.org_unit, f"{req.task}_llm")
        ),
    )


def _llm_provider(catalog: YamlModelCatalog, env: Mapping[str, str]) -> LlmProvider:
    # Imports différés : les SDK n'interviennent pas dans les autres commandes.
    from intendant.socle.llm.infrastructure.bedrock import BedrockProvider  # noqa: PLC0415
    from intendant.socle.llm.infrastructure.providers import (  # noqa: PLC0415
        AnthropicProvider,
        OpenAICompatibleProvider,
        ProviderRouter,
        SimulatedProvider,
    )

    if env.get("INTENDANT_LLM_PROFILE") == "bedrock-demo":
        return ProviderRouter({"bedrock": BedrockProvider()})
    if env.get("INTENDANT_LLM_SIMULATION") == "1":
        return SimulatedProvider()
    return ProviderRouter(
        {
            "anthropic": AnthropicProvider(),
            "openai_compatible": OpenAICompatibleProvider(catalog.endpoints, env),
            "bedrock": BedrockProvider(),
        }
    )


def build_workflow_services(
    pack_dir: Path,
    environ: Mapping[str, str] | None = None,
    tracer_provider: TracerProvider | None = None,
) -> WorkflowServices:
    """Postgres si `INTENDANT_DATABASE_URL` est défini, sinon SQLite dans le pack (démo)."""
    # Imports différés : LangGraph coûte ~1 s au démarrage de chaque commande.
    from intendant.socle.orchestration.infrastructure.approbation_graph import (  # noqa: PLC0415
        WORKFLOW,
        approbation_definition,
    )
    from intendant.socle.orchestration.infrastructure.runner import (  # noqa: PLC0415
        LangGraphRunner,
        UuidRunIds,
    )
    from intendant.socle.orchestration.infrastructure.waiting_graph import (  # noqa: PLC0415
        waiting_definition,
    )

    env = os.environ if environ is None else environ
    otel = tracer_provider if tracer_provider is not None else _tracer_provider(env)
    tracer = OtelTracer(otel, product=ORGANISATION_PRODUCT)
    audit = AuditRecorder(
        JsonlAuditLog(pack_dir / AUDIT_LOG), SystemClock(), audit_actor(env), ORGANISATION_PRODUCT
    )
    resolve = build_pack_services(pack_dir, env, otel).resolve
    store = _workflow_store(pack_dir, env)
    lecture, extraction, controles, decision, action = _document_steps(pack_dir, env, otel)
    runner = LangGraphRunner(
        {
            WORKFLOW: approbation_definition(PackApprovalPolicy(resolve)),
            # Produit A : document reçu, enregistré (S14), facture électronique lue sans
            # LLM (S15), ou extraction visuelle (S16), puis contrôles métier (S17).
            DOCUMENT_WORKFLOW: waiting_definition(
                DOCUMENT_WORKFLOW,
                RECORD_STEP,
                WAIT_STEP,
                WORKFLOW_INPUTS,
                OPTIONAL_INPUTS,
                step=lecture,
                followup=extraction,
                following=(controles, decision, action),
                review_waits=(VALIDATION_WAIT_STEP, CONTROLS_REVIEW_STEP),
                review_followup=DRAFT_STEP,
                retries={
                    DRAFT_RETRY: DRAFT_STEP,
                    **{
                        GOVERNANCE_WAIT_PREFIX + step.name: step.name
                        for step in (lecture, extraction, controles, decision)
                    },
                },
            ),
        },
        StepJournal(audit, tracer),
        store.saver,
    )

    def retry(run_id: str) -> RunState:
        with store.lock(run_id):
            return runner.retry(run_id)

    return WorkflowServices(
        start=StartWorkflow(runner, UuidRunIds(), audit, tracer, lock=store.lock),
        resume=ResumeWorkflow(runner, audit, tracer),
        runs=GetRun(runner),
        inspect_runs=runner.inspect_runs,
        inspect_run=runner.inspect_run,
        close=store.close,
        lock=store.lock,
        resume_review=runner.resume_review,
        retry=retry,
    )


def _document_steps(  # noqa: C901, PLR0915 (composition des étapes du produit)
    pack_dir: Path, env: Mapping[str, str], otel: TracerProvider
) -> tuple[ProductStep, ProductStep, ProductStep, ProductStep, ProductStep]:
    """Les étapes produit délèguent le traitement au contexte documents."""
    from intendant.bootstrap.drafts import draft_step  # noqa: PLC0415 (cycle de composition)
    from intendant.bootstrap.ingestion import (  # noqa: PLC0415 (cycle de composition)
        build_document_controls,
        build_document_extraction,
        build_document_validation,
        build_einvoice_reading,
    )

    # LangGraph se charge uniquement lors de la composition des traitements.
    from intendant.socle.orchestration.infrastructure.waiting_graph import (  # noqa: PLC0415
        ProductStep,
        StepResult,
    )

    reading = build_einvoice_reading(pack_dir, env)
    extraction = build_document_extraction(pack_dir, env)
    controls = build_document_controls(pack_dir, env)
    validation = build_document_validation(pack_dir, env)
    tracer = OtelTracer(otel, product="documents")
    switches = Switches(pack_dir)

    destinations = {
        Next.CONTROLS: CONTROLS_STEP,
        Next.EXTRACTION: EXTRACTION_STEP,
        Next.REFUSAL: None,
    }

    def read(org_unit: str, inputs: Mapping[str, str], _previous: Mapping[str, Any]) -> StepResult:
        if not document_reference_matches(org_unit, inputs):
            return StepResult("reference_invalide", None)
        result = reading.execute(org_unit, inputs)
        return StepResult(result.outcome, destinations[result.next], result.data)

    def extract(
        org_unit: str, inputs: Mapping[str, str], previous: Mapping[str, Any]
    ) -> StepResult:
        with tracer.span("documents.extraction", org_unit):
            result = extraction.execute(org_unit, inputs, previous)
        if result.reason:
            wait = LOT_REVIEW_STEP if LOT_AMBIGU in result.data.get("revues", ()) else WAIT_STEP
            return StepResult(result.reason, wait, result.data)
        return StepResult("extraite", CONTROLS_STEP, result.data)

    def check(org_unit: str, inputs: Mapping[str, str], previous: Mapping[str, Any]) -> StepResult:
        with tracer.span("documents.controles", org_unit):
            data = controls.execute(org_unit, inputs["empreinte"], previous)
        return StepResult(data["bilan_controles"], DECISION_STEP, data)

    def decide(org_unit: str, inputs: Mapping[str, str], previous: Mapping[str, Any]) -> StepResult:
        with tracer.span("documents.validation", org_unit):
            data = validation.propose(org_unit, inputs["empreinte"], previous)
        if not pending_pieces(data):
            return StepResult("automatique", DRAFT_STEP, data, decision="approuve_auto")
        wait = (
            VALIDATION_WAIT_STEP if data["bilan_controles"] == "conforme" else CONTROLS_REVIEW_STEP
        )
        return StepResult("en_attente", wait, data, versioned_review=True)

    def gated(step: ProductStep, tool: str = "produit") -> ProductStep:
        wait = GOVERNANCE_WAIT_PREFIX + step.name

        def run(unit: str, inputs: Mapping[str, str], previous: Mapping[str, Any]) -> StepResult:
            if not switches.paused(unit, tool):
                try:
                    return step.run(unit, inputs, previous)
                except CompletionPausedError:
                    # La pause LLM a pu être activée après le début de l'étape.
                    pass
            return StepResult("arret_gouvernance", wait, previous)

        return ProductStep(step.name, run, (*step.waits, wait))

    return (
        gated(ProductStep(EINVOICE_STEP, read, (CONTROLS_WAIT_STEP,))),
        gated(ProductStep(EXTRACTION_STEP, extract, (CONTROLS_WAIT_STEP, LOT_REVIEW_STEP))),
        gated(ProductStep(CONTROLS_STEP, check)),
        gated(
            ProductStep(DECISION_STEP, decide, (VALIDATION_WAIT_STEP, CONTROLS_REVIEW_STEP)),
            "validation",
        ),
        draft_step(pack_dir, env, tracer),
    )


def _workflow_store(pack_dir: Path, env: Mapping[str, str]) -> CheckpointStore:
    from intendant.socle.orchestration.infrastructure.checkpointers import (  # noqa: PLC0415
        postgres_store,
        sqlite_store,
    )

    if url := env.get("INTENDANT_DATABASE_URL", "").strip():
        return postgres_store(url)
    return sqlite_store(pack_dir / WORKFLOW_STORE)


def build_supplier_index(pack_dir: Path, env: Mapping[str, str]) -> SupplierIndex:
    @contextmanager
    def open_projection() -> Iterator[Projection]:
        store = _workflow_store(pack_dir, env)

        def project(run_id: str) -> tuple[str, tuple[SupplierEntry, ...]] | None:
            current = store.read_data(DOCUMENT_WORKFLOW, run_id)
            if current is None:
                return None
            revision, run = current
            return revision, supplier_entries(run)

        try:
            yield project
        finally:
            store.close()

    url = env.get("INTENDANT_DATABASE_URL", "").strip()
    return SupplierIndex(url or pack_dir / WORKFLOW_STORE, open_projection)


def build_llm_spending(pack_dir: Path) -> MonthlySpending:
    return MonthlySpending(JsonlCostLedger(pack_dir / COST_LEDGER))


def build_audit_verifier(pack_dir: Path) -> VerifyAuditLog:
    return VerifyAuditLog(JsonlAuditLog(pack_dir / AUDIT_LOG))


def build_scim_source(export_dir: Path) -> DirectorySource:
    """Export SCIM 2.0 : dossier contenant `Users.json` et `Groups.json`."""
    return ScimExportReader(export_dir)


def audit_actor(env: Mapping[str, str]) -> str:
    """Acteur des événements : `INTENDANT_ACTOR` (`oidc:<sujet>`…) ou `local:<compte système>`.

    Un `INTENDANT_ACTOR` hors format est refusé par le domaine de l'audit, à la première action.
    """
    if actor := env.get("INTENDANT_ACTOR", "").strip():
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


def build_demo_generator() -> GenerateDemoGroup:
    """Générateur du groupe fictif, écrit en fichiers (S9)."""
    return GenerateDemoGroup(JsonFilesDatasetWriter(), PdfDocumentRenderer())


def build_demo_injector(env: Mapping[str, str] | None = None) -> InjectDemoGroup:
    """Injection du groupe fictif dans les ERP du profil `erp` (S12). Une entité n'a d'ERP que
    si ses variables sont définies (fichiers `*-injection.env` du volume des secrets)."""
    env = os.environ if env is None else env
    erps: dict[str, ErpInjector] = {}
    odoo = [env.get(f"INTENDANT_ODOO_{name}") for name in ("URL", "DATABASE", "API_KEY")]
    if all(odoo):
        url, database, key = (value or "" for value in odoo)
        erps["exemple-france"] = OdooInjector(OdooClient(url, database, key))
    erpnext = [env.get(f"INTENDANT_ERPNEXT_{name}") for name in ("URL", "API_KEY", "API_SECRET")]
    if all(erpnext):
        url, key, secret = (value or "" for value in erpnext)
        erps["exemple-deutschland"] = ErpNextInjector(ErpNextClient(url, key, secret))
    return InjectDemoGroup(JsonFilesDatasetReader(), erps)

"""Point d'entrée `intendant` : CLI câblée avec les adaptateurs réels."""

from __future__ import annotations

from typing import Annotated

import typer

from intendant.bootstrap.evaluation import evaluate_documents
from intendant.bootstrap.ingestion import build_ingestion_services
from intendant.bootstrap.knowledge import (
    build_knowledge_assistant,
    build_knowledge_search,
    build_knowledge_services,
)
from intendant.bootstrap.services import (
    build_audit_verifier,
    build_demo_generator,
    build_demo_injector,
    build_document_catalog,
    build_llm_gateway,
    build_llm_spending,
    build_pack_services,
    build_scim_source,
    build_workflow_services,
)
from intendant.connaissances.entrypoints.cli import build_knowledge_cli
from intendant.demo.entrypoints.cli import build_demo_cli
from intendant.documents.entrypoints.cli import build_documents_cli
from intendant.gouvernance.entrypoints.cli import build_evaluation_cli
from intendant.organisation.entrypoints.cli import build_directory_cli, build_pack_cli
from intendant.socle.audit.entrypoints.cli import build_audit_cli
from intendant.socle.llm.entrypoints.cli import build_llm_cli
from intendant.socle.orchestration.entrypoints.cli import build_workflow_cli

app = typer.Typer(
    help="Intendant : infrastructure d'agents IA qui s'adapte à chaque organisation.",
    no_args_is_help=True,
)
app.add_typer(build_pack_cli(build_pack_services), name="pack")
app.add_typer(build_directory_cli(build_pack_services, build_scim_source), name="directory")
app.add_typer(build_evaluation_cli(evaluate_documents), name="eval")
app.add_typer(build_audit_cli(build_audit_verifier), name="audit")
app.add_typer(build_llm_cli(build_llm_gateway, build_llm_spending), name="llm")
app.add_typer(build_workflow_cli(build_workflow_services), name="workflow")
app.add_typer(build_demo_cli(build_demo_generator, build_demo_injector), name="demo")
app.add_typer(
    build_knowledge_cli(
        build_knowledge_services, build_knowledge_search, build_knowledge_assistant
    ),
    name="connaissances",
)
app.add_typer(
    build_documents_cli(build_document_catalog, build_ingestion_services), name="documents"
)


@app.command()
def serve(
    host: Annotated[str, typer.Option(help="Adresse d'écoute ; 0.0.0.0 dans un conteneur")] = (
        "127.0.0.1"
    ),
    port: Annotated[int, typer.Option(min=1, max=65535, help="Port d'écoute")] = 8000,
) -> None:
    """Démarre l'API HTTP (santé, configuration effective, contrat OpenAPI sur /openapi.json)."""
    # Imports différés : FastAPI et uvicorn ne ralentissent pas les autres commandes.
    import uvicorn  # noqa: PLC0415

    from intendant.bootstrap.api import InvalidApiConfigurationError, create_app  # noqa: PLC0415
    from intendant.socle.sante.infrastructure.probes import (  # noqa: PLC0415
        InvalidProbeAddressError,
    )

    try:
        api = create_app()
    except (InvalidProbeAddressError, InvalidApiConfigurationError) as error:
        typer.echo(f"API impossible à démarrer : {error}", err=True)
        raise typer.Exit(2) from None
    uvicorn.run(api, host=host, port=port, proxy_headers=False, server_header=False)

"""Point d'entrée `morphic` : CLI câblée avec les adaptateurs réels."""

from __future__ import annotations

import typer

from morphic.bootstrap.services import (
    build_audit_verifier,
    build_llm_gateway,
    build_llm_spending,
    build_pack_services,
    build_scim_source,
    build_workflow_services,
)
from morphic.organisation.entrypoints.cli import build_directory_cli, build_pack_cli
from morphic.socle.audit.entrypoints.cli import build_audit_cli
from morphic.socle.llm.entrypoints.cli import build_llm_cli
from morphic.socle.orchestration.entrypoints.cli import build_workflow_cli

app = typer.Typer(
    help="Morphic : infrastructure d'agents IA qui s'adapte à chaque organisation.",
    no_args_is_help=True,
)
app.add_typer(build_pack_cli(build_pack_services), name="pack")
app.add_typer(build_directory_cli(build_pack_services, build_scim_source), name="directory")
app.add_typer(build_audit_cli(build_audit_verifier), name="audit")
app.add_typer(build_llm_cli(build_llm_gateway, build_llm_spending), name="llm")
app.add_typer(build_workflow_cli(build_workflow_services), name="workflow")

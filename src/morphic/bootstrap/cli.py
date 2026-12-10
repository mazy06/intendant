"""Point d'entrée `morphic` : CLI câblée avec les adaptateurs réels."""

from __future__ import annotations

import typer

from morphic.bootstrap.services import build_pack_services, build_scim_source
from morphic.organisation.entrypoints.cli import build_directory_cli, build_pack_cli

app = typer.Typer(
    help="Morphic : infrastructure d'agents IA qui s'adapte à chaque organisation.",
    no_args_is_help=True,
)
app.add_typer(build_pack_cli(build_pack_services), name="pack")
app.add_typer(build_directory_cli(build_pack_services, build_scim_source), name="directory")

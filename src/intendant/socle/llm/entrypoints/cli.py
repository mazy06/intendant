"""Commandes `llm complete` (un appel par la passerelle) et `llm spend` (dépenses du mois).

Codes de sortie : 0 succès, 1 appel refusé (routage, budget), 2 échec (fournisseur, règles,
journal d'audit ou registre des coûts indisponibles).
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer

from intendant.socle.audit.public import AuditLogError, InvalidAuditEntryError
from intendant.socle.llm.public import (
    BudgetExceededError,
    CompletionRequest,
    LlmError,
    LlmGateway,
    MonthlySpending,
    Prompt,
    RoutingRefusedError,
)

GatewayFactory = Callable[[Path], LlmGateway]
SpendingFactory = Callable[[Path], MonthlySpending]
EXIT_REFUSED = 1
EXIT_FAILED = 2


def build_llm_cli(gateway_for: GatewayFactory, spending_for: SpendingFactory) -> typer.Typer:
    cli = typer.Typer(
        help="Passerelle LLM : routage par UO, budget mensuel, coût imputé.", no_args_is_help=True
    )

    @cli.command()
    def complete(
        pack: Annotated[Path, typer.Argument(help="Dossier du pack client")],
        uo: Annotated[str, typer.Option(help="UO à laquelle l'appel est imputé")],
        produit: Annotated[str, typer.Option(help="Produit appelant (identifiant)")],
        tache: Annotated[str, typer.Option(help="Tâche (identifiant), pour les traces")],
        instructions: Annotated[str, typer.Option(help="Instructions de confiance")],
        donnees: Annotated[
            Path | None, typer.Option(help="Fichier des données ; entrée standard sinon")
        ] = None,
        sensible: Annotated[  # noqa: FBT002 (option booléenne --sensible, imposée par Typer)
            bool, typer.Option(help="Tâche sensible : modèle imposé par llm.sensitive_tasks")
        ] = False,
        max_jetons: Annotated[int, typer.Option(help="Jetons de sortie au plus")] = 4000,
    ) -> None:
        """Envoie un appel par la passerelle et affiche la réponse, le modèle et le coût."""
        data = donnees.read_text(encoding="utf-8") if donnees else sys.stdin.read()
        try:
            request = CompletionRequest(
                uo, produit, tache, Prompt(instructions, data), sensible, max_jetons
            )
            completion = gateway_for(pack).complete(request)
        except (RoutingRefusedError, BudgetExceededError) as error:
            typer.echo(f"Appel refusé : {error}", err=True)
            raise typer.Exit(EXIT_REFUSED) from None
        except (LlmError, ValueError, AuditLogError, InvalidAuditEntryError) as error:
            typer.echo(f"Appel impossible : {error}", err=True)
            raise typer.Exit(EXIT_FAILED) from None
        typer.echo(completion.text)
        typer.echo(
            f"Modèle : {completion.model} ; jetons : {completion.input_tokens} en entrée, "
            f"{completion.output_tokens} en sortie ; coût : {completion.cost_eur} €",
            err=True,
        )

    @cli.command()
    def spend(
        pack: Annotated[Path, typer.Argument(help="Dossier du pack client")],
        mois: Annotated[
            str | None, typer.Option(help="Mois AAAA-MM ; le mois courant sinon")
        ] = None,
    ) -> None:
        """Dépenses LLM du mois par UO (réservations en cours comprises)."""
        month = mois or datetime.now(UTC).strftime("%Y-%m")
        try:
            spent = spending_for(pack).execute(month)
        except LlmError as error:
            typer.echo(f"Registre des coûts illisible : {error}", err=True)
            raise typer.Exit(EXIT_FAILED) from None
        if not spent:
            typer.echo(f"Aucune dépense en {month}.")
        for unit, amount in sorted(spent.items()):
            typer.echo(f"{unit or '(groupe)'} : {amount} €")

    return cli

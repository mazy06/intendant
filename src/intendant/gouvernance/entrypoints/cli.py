"""Commande d'évaluation et codes de sortie de la porte qualité."""

import json
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Literal

import typer

from intendant.gouvernance.application.evaluation import EvaluationError, Report

EvaluatePack = Callable[[Path, str], Report]


def build_evaluation_cli(evaluate_pack: EvaluatePack) -> typer.Typer:
    cli = typer.Typer(help="Évaluer un produit sur le corpus versionné du pack.")

    @cli.command()
    def run(
        *,
        pack: Annotated[Path, typer.Option(file_okay=False, readable=True)],
        produit: Annotated[Literal["documents"], typer.Option()],
        rapport: Annotated[Path | None, typer.Option()] = None,
        reel: Annotated[
            bool, typer.Option("--reel", help="Appeler explicitement les fournisseurs du pack.")
        ] = False,
    ) -> None:
        """Retourne 1 si la porte qualité échoue et 2 si l'évaluation est inutilisable."""
        try:
            mode = "reel" if reel else "rejeu"
            if not pack.is_dir() and pack.parent == Path("."):
                pack = Path("packs") / pack
            result = evaluate_pack(pack, mode)
            payload = {
                "produit": produit,
                "mode": mode,
                "seuil": float(result.baseline.minimum),
                "tolerance_regression": float(result.baseline.regression),
                "scores": [
                    {
                        "groupe": group,
                        "reussis": score.passed,
                        "total": score.count,
                        "score": float(score.rate),
                    }
                    for group, score in sorted(result.scores.items())
                ],
                "violations": [
                    {"groupe": violation.group, "motif": violation.reason}
                    for violation in result.violations
                ],
                "echecs": result.failed_checks,
            }
            output = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
            if rapport is not None:
                with TemporaryDirectory(dir=rapport.parent, prefix=".evaluation-") as directory:
                    staged = Path(directory) / "rapport.json"
                    staged.write_text(output, encoding="utf-8")
                    staged.replace(rapport)
            typer.echo(output, nl=False)
        except (EvaluationError, OSError) as exc:
            typer.echo(f"Évaluation impossible. {exc}", err=True)
            raise typer.Exit(2) from None
        if result.violations:
            raise typer.Exit(1)

    return cli

"""Publie les seuls compteurs S22 et S21 dans un même résumé Markdown."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import TextIO
from xml.etree import ElementTree

_GROUPS = {
    "Injection documentaire": frozenset({"test_extraction_injection"}),
    "Isolation et accès": frozenset(
        {"test_mcp_documents", "test_demandes_brouillons_mcp", "test_validation_documents"}
    ),
    "Surcharges de sécurité": frozenset({"test_configuration_effective", "test_types_de_document"}),
}
_SCORE_GROUP = re.compile(r"(?:global|langue:[a-zA-Z-]+|uo:[a-zA-Z0-9_/-]+)")


def security_summary(path: Path) -> tuple[list[str], bool]:
    lines = ["## Sécurité Documents", ""]
    try:
        # Fichier produit par pytest dans la même exécution. Aucun contenu de test n'est publié.
        cases = ElementTree.parse(path).findall(".//testcase")  # noqa: S314 (JUnit local)
    except (OSError, ElementTree.ParseError):
        return [*lines, "Rapport JUnit indisponible."], False

    totals: Counter[str] = Counter()
    passes: Counter[str] = Counter()
    outcomes: Counter[str] = Counter()
    groups = {module: group for group, modules in _GROUPS.items() for module in modules}
    for case in cases:
        module = case.get("classname", "").rsplit(".", maxsplit=1)[-1]
        group = groups.get(module, "Autres")
        outcome = next(
            (state for state in ("error", "failure", "skipped") if case.find(state) is not None),
            "passed",
        )
        totals[group] += 1
        outcomes[outcome] += 1
        passes[group] += int(outcome == "passed")

    passed, total = outcomes["passed"], len(cases)
    lines += [
        f"**{passed} / {total}** tests réussis.",
        "",
        "| Famille | Réussis | Total |",
        "| --- | ---: | ---: |",
    ]
    lines += [f"| {group} | {passes[group]} | {totals[group]} |" for group in _GROUPS]
    if totals["Autres"]:
        lines.append(f"| Autres | {passes['Autres']} | {totals['Autres']} |")
    lines += [
        "",
        f"Échecs {outcomes['failure']}, erreurs {outcomes['error']}, "
        f"ignorés {outcomes['skipped']}.",
    ]
    missing = [group for group in _GROUPS if not totals[group]]
    if missing:
        lines += ["", f"Familles non couvertes. {', '.join(missing)}."]
    return lines, passed == total and not missing


def _score_row(row: object) -> tuple[str, int, int] | None:
    if not isinstance(row, dict):
        return None
    group, passed, total = (row.get(key) for key in ("groupe", "reussis", "total"))
    if (
        isinstance(group, str)
        and _SCORE_GROUP.fullmatch(group)
        and type(passed) is int
        and type(total) is int
        and 0 <= passed <= total
        and total > 0
    ):
        return group, passed, total
    return None


def evaluation_summary(contents: TextIO) -> tuple[list[str], bool]:
    lines = ["## Évaluation Documents", ""]
    try:
        report = json.load(contents)
    except (OSError, ValueError):
        return [*lines, "Rapport d'évaluation indisponible."], False
    if not isinstance(report, dict) or not isinstance(report.get("scores"), list):
        return [*lines, "Rapport d'évaluation invalide."], False
    rows = [_score_row(row) for row in report["scores"]]
    if not rows or None in rows:
        return [*lines, "Scores d'évaluation invalides."], False

    lines += ["| Périmètre | Vérifications réussies | Score |", "| --- | ---: | ---: |"]
    for row in rows:
        if row is not None:
            group, passed, total = row
            lines.append(f"| {group} | {passed} / {total} | {passed / total:.1%} |")
    gate_passed = report.get("violations") == []
    lines += ["", "Porte qualité franchie." if gate_passed else "Porte qualité bloquée."]
    return lines, gate_passed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--securite", required=True, type=Path)
    parser.add_argument("--evaluation", type=argparse.FileType("r", encoding="utf-8"))
    args = parser.parse_args()
    lines, passed = security_summary(args.securite)
    if args.evaluation is not None:
        with args.evaluation as evaluation_file:
            evaluation, evaluation_passed = evaluation_summary(evaluation_file)
        lines += ["", *evaluation]
        passed = passed and evaluation_passed
    print("\n".join(lines))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

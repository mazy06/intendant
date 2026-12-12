"""Rejoue l'ajout d'une BU fictive avec le pack, l'annuaire et la CLI réels."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
UNIT = "exemple-france/bu-maintenance"
GROUP = "GRP-FR-MAINTENANCE"
DEMO_PACK = ROOT / "packs/exemple-groupe"


def run(*arguments: str) -> str:
    command = [str(Path(sys.executable).with_name("intendant")), *arguments]
    # L'exécutable vient du même environnement Python et tous les arguments sont locaux et fixes.
    result = subprocess.run(  # noqa: S603
        command, capture_output=True, text=True, timeout=30, check=False
    )
    if result.returncode:
        raise SystemExit(result.stdout + result.stderr)
    return result.stdout


def declare_unit(pack: Path, scim: Path) -> None:
    group_file = scim / "Groups.json"
    groups = json.loads(group_file.read_text(encoding="utf-8"))
    groups["Resources"].append(
        {
            "schemas": ["urn:ietf:params:scim:schemas:core:2.0:Group"],
            "id": "g-s27-maintenance",
            "displayName": GROUP,
            "members": [{"value": "u-002", "type": "User"}],
        }
    )
    groups["totalResults"] = groups["itemsPerPage"] = len(groups["Resources"])
    group_file.write_text(json.dumps(groups, indent=2) + "\n", encoding="utf-8")

    with (pack / "directory.yaml").open("a", encoding="utf-8") as mapping:
        mapping.write(f"\n  - group: {GROUP}\n    org_unit: {UNIT}\n")
    (pack / "overlays" / f"{UNIT}.yaml").write_text(
        "budgets:\n  llm_monthly_eur: 120\n", encoding="utf-8"
    )


def main() -> None:
    started = perf_counter()
    with TemporaryDirectory(prefix="intendant-s27-") as directory:
        pack = shutil.copytree(
            DEMO_PACK,
            Path(directory) / "pack",
            ignore=shutil.ignore_patterns(".intendant", "depot"),
        )
        scim = pack / "annuaire-demo"
        declare_unit(pack, scim)
        run("directory", "import", str(pack), "--scim", str(scim))
        run("pack", "validate", str(pack))
        resolved = run("pack", "resolve", str(pack), "--ou", UNIT)
        values = dict(line.split(" = ", 1) for line in resolved.splitlines() if " = " in line)
        print("validation=ok")
        print(f"budget={values['budgets.llm_monthly_eur']}")
        print(f"connecteur={values['connectors.erp.type']}")
        print(f"seuil_facture={values['products.documents.types.facture.auto_validate_threshold']}")
        for first, last in (("bruno", "petit"), ("clara", "weber")):
            result = run("directory", "user", str(pack), f"{first}.{last}@exemple-industries.test")
            units = [
                line.removeprefix("- ") for line in result.splitlines() if line.startswith("- ")
            ]
            print(f"unites_{first}={','.join(units)}")
        print(f"secondes={perf_counter() - started:.3f}")


if __name__ == "__main__":
    main()

"""Prépare le pack fictif utilisé par le profil cloud S26."""

import shutil
from pathlib import Path
from typing import Any

import yaml


def _read(path: Path) -> dict[str, Any]:
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise TypeError(f"{path.name} : document YAML attendu")
    return value


def _write(path: Path, data: dict[str, Any]) -> None:
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def prepare_pack(source: Path, target: Path) -> Path:
    """Conserve les règles métier du pack fictif et remplace ses modèles et budgets cloud."""
    shutil.copytree(
        source, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".intendant", "depot")
    )
    root = target / "pack.yaml"
    pack = _read(root)
    defaults = pack["defaults"]
    defaults["llm"] = {"default": "bedrock-nova-lite", "sensitive_tasks": "bedrock-nova-lite"}
    defaults["budgets"]["llm_monthly_eur"] = 5
    _write(root, pack)

    for path in (target / "overlays").rglob("*.yaml"):
        overlay = _read(path)
        # Chaque plafond explicite reste au plus à son montant d'origine.
        budgets = overlay.setdefault("budgets", {})
        if "llm_monthly_eur" in budgets or path.name == "_entite.yaml":
            budgets["llm_monthly_eur"] = min(2, budgets.get("llm_monthly_eur", 2))
        if path.parent.name == "exemple-deutschland" and path.name == "_entite.yaml":
            overlay["llm"] = {
                "default": "bedrock-nova-micro",
                "sensitive_tasks": "bedrock-nova-micro",
            }
        _write(path, overlay)
    return target


if __name__ == "__main__":
    prepare_pack(Path("/app/packs/exemple-groupe"), Path("/run/intendant-pack/demo"))

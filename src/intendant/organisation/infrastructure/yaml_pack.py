"""Adaptateurs fichiers YAML : pack client et politique de fusion du produit."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import yaml

from intendant.organisation.application.errors import PackUnreadableError
from intendant.organisation.domain.configuration import (
    ConfigValue,
    Layer,
    MergePolicy,
    MergeStrategy,
    PackFile,
)
from intendant.organisation.domain.directory import GroupMapping
from intendant.organisation.domain.org_unit import InvalidOrgUnitPathError, OrgUnitPath

BASE_SOURCE = "produit/defaults.yaml"
GROUP_FILE = "pack.yaml"
GROUP_SECTION = "defaults"
OVERLAYS_DIR = "overlays"
ENTITY_FILE = "_entite.yaml"
DIRECTORY_KEY = "directory"


def _read_mapping(path: Path, label: str) -> Mapping[str, ConfigValue]:
    """Lit un fichier YAML qui doit contenir un dictionnaire (fichier vide = dictionnaire vide)."""
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise PackUnreadableError(f"{label} : fichier introuvable") from error
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        where = f" (ligne {mark.line + 1})" if mark is not None else ""
        raise PackUnreadableError(f"{label} : YAML invalide{where}") from error
    if document is None:
        return {}
    if not isinstance(document, Mapping):
        raise PackUnreadableError(f"{label} : un dictionnaire est attendu")
    return document


class YamlPackSource:
    """Lit un pack `packs/<tenant>/` ; l'arbre des UO est déduit de `overlays/`.

    Une entité est un dossier (ses valeurs dans `_entite.yaml`, facultatif) ; une feuille
    est un fichier `<uo>.yaml`.
    """

    def __init__(self, pack_dir: Path, base_file: Path) -> None:
        self._pack_dir = pack_dir
        self._base_file = base_file

    def base_layer(self) -> Layer:
        return Layer(BASE_SOURCE, _read_mapping(self._base_file, BASE_SOURCE))

    def layers_for(self, org_unit: OrgUnitPath) -> Sequence[Layer]:
        layers = [self._group_layer()]
        for unit in org_unit.lineage():
            relative = self._overlay_file(unit)
            if relative is not None:
                layers.append(Layer(relative, _read_mapping(self._pack_dir / relative, relative)))
        return layers

    def org_units(self) -> Sequence[OrgUnitPath]:
        root = self._pack_dir / OVERLAYS_DIR
        if not root.is_dir():
            return []
        units = {
            self._unit_of(path.relative_to(root)) for path in root.rglob("*") if self._is_unit(path)
        }
        return sorted(units, key=lambda u: u.value)

    def files(self) -> Sequence[PackFile]:
        pack = PackFile(GROUP_FILE, "pack", _read_mapping(self._pack_dir / GROUP_FILE, GROUP_FILE))
        sources = sorted(
            (relative, unit)
            for unit in self.org_units()
            if (relative := self._overlay_file(unit)) is not None
        )
        overlays = [
            PackFile(source, "overlay", _read_mapping(self._pack_dir / source, source), unit)
            for source, unit in sources
        ]
        return [pack, *overlays]

    def directory_mappings(self) -> Sequence[GroupMapping]:
        name = _read_mapping(self._pack_dir / GROUP_FILE, GROUP_FILE).get(DIRECTORY_KEY)
        if name is None:
            return []
        if not isinstance(name, str) or Path(name).name != name or not name.endswith(".yaml"):
            raise PackUnreadableError(
                f"{GROUP_FILE} : « {DIRECTORY_KEY} » doit nommer un fichier .yaml du pack"
            )
        entries = _read_mapping(self._pack_dir / name, name).get("mappings", [])
        if not isinstance(entries, list):
            raise PackUnreadableError(f"{name} : « mappings » doit être une liste")
        return [_group_mapping(name, index, entry) for index, entry in enumerate(entries, 1)]

    def _group_layer(self) -> Layer:
        document = _read_mapping(self._pack_dir / GROUP_FILE, GROUP_FILE)
        group = document.get(GROUP_SECTION, {})
        if not isinstance(group, Mapping):
            raise PackUnreadableError(
                f"{GROUP_FILE} : la section « {GROUP_SECTION} » doit être un dictionnaire"
            )
        return Layer(GROUP_FILE, group)

    def _overlay_file(self, unit: OrgUnitPath) -> str | None:
        """Chemin relatif du fichier de surcharge de l'UO, ou `None` si elle n'en a pas."""
        folder = Path(OVERLAYS_DIR, unit.value)
        if (self._pack_dir / folder).is_dir():
            entity = folder / ENTITY_FILE
            return entity.as_posix() if (self._pack_dir / entity).is_file() else None
        leaf = folder.with_suffix(".yaml")
        return leaf.as_posix() if (self._pack_dir / leaf).is_file() else None

    @staticmethod
    def _is_unit(path: Path) -> bool:
        return path.is_dir() or (path.suffix == ".yaml" and path.name != ENTITY_FILE)

    @staticmethod
    def _unit_of(relative: Path) -> OrgUnitPath:
        raw = (
            relative.with_suffix("").as_posix()
            if relative.suffix == ".yaml"
            else relative.as_posix()
        )
        try:
            return OrgUnitPath(raw)
        except InvalidOrgUnitPathError as error:
            raise PackUnreadableError(
                f"{OVERLAYS_DIR}/{relative.as_posix()} : nom d'UO invalide"
            ) from error


def _group_mapping(label: str, index: int, entry: object) -> GroupMapping:
    """Une entrée `{group: <nom affiché>, org_unit: <chemin d'UO>}` du mapping d'annuaire."""
    if isinstance(entry, Mapping):
        group, unit = entry.get("group"), entry.get("org_unit")
        if isinstance(group, str) and group and isinstance(unit, str) and unit:
            try:
                return GroupMapping(group, OrgUnitPath(unit))
            except InvalidOrgUnitPathError as error:
                raise PackUnreadableError(
                    f"{label} : entrée {index}, chemin d'UO invalide"
                ) from error
    raise PackUnreadableError(f"{label} : entrée {index}, attendu {{group: ..., org_unit: ...}}")


class YamlMergePolicyProvider:
    """Lit la politique de fusion : `strategies: {chemin: stratégie}`."""

    def __init__(self, policy_file: Path) -> None:
        self._policy_file = policy_file

    def load(self) -> MergePolicy:
        label = self._policy_file.name
        strategies = _read_mapping(self._policy_file, label).get("strategies", {})
        if not isinstance(strategies, Mapping):
            raise PackUnreadableError(f"{label} : « strategies » doit être un dictionnaire")
        known = {s.value: s for s in MergeStrategy}
        unknown = sorted(str(v) for v in strategies.values() if v not in known)
        if unknown:
            raise PackUnreadableError(
                f"{label} : stratégies inconnues {unknown}, attendues {sorted(known)}"
            )
        return MergePolicy({str(path): known[str(name)] for path, name in strategies.items()})

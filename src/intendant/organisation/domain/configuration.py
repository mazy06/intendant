"""Configuration hiérarchique : fusion des couches et règles « le plus restrictif l'emporte »."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal, TypeGuard, cast

from intendant.organisation.domain.org_unit import OrgUnitPath

ConfigValue = object
"""Valeur de configuration lue d'un pack (scalaire, liste ou dictionnaire imbriqué)."""


class MergeStrategy(StrEnum):
    """Manière de combiner la valeur héritée et la valeur d'une surcharge."""

    LOWEST_WINS = "plus_bas_l_emporte"
    LIST_APPEND = "liste_ajout"
    CEILING = "plafond"
    FLOOR = "plancher"
    GROWING_SET = "ensemble_croissant"
    BUDGET = "budget"
    FIXED = "valeur_fixe"
    STRICTER_APPROVAL = "approbation_renforcee"


@dataclass(frozen=True, slots=True)
class MergePolicy:
    """Stratégie de fusion par chemin de paramètre ; `plus_bas_l_emporte` par défaut.

    Un segment `*` remplace exactement un segment du chemin (un type de document, par
    exemple) ; un chemin exact l'emporte sur un joker. Complexité : O(J) pour J jokers.
    """

    strategies: Mapping[str, MergeStrategy] = field(default_factory=dict)

    def strategy_for(self, path: str) -> MergeStrategy:
        if path in self.strategies:
            return self.strategies[path]
        segments = path.split(".")
        return next(
            (
                strategy
                for pattern, strategy in self.strategies.items()
                if WILDCARD in pattern and _matches(pattern.split("."), segments)
            ),
            MergeStrategy.LOWEST_WINS,
        )


WILDCARD = "*"


def _matches(pattern: Sequence[str], segments: Sequence[str]) -> bool:
    return len(pattern) == len(segments) and all(
        expected in {WILDCARD, actual} for expected, actual in zip(pattern, segments, strict=True)
    )


PackFileKind = Literal["pack", "overlay"]


@dataclass(frozen=True, slots=True)
class PackFile:
    """Un fichier du pack tel qu'écrit par l'intégrateur, avant toute fusion."""

    source: str
    kind: PackFileKind
    content: Mapping[str, ConfigValue]
    org_unit: OrgUnitPath | None = None  # l'UO d'une surcharge ; None pour pack.yaml


@dataclass(frozen=True, slots=True)
class Layer:
    """Une couche de configuration et le fichier dont elle provient."""

    source: str
    values: Mapping[str, ConfigValue]


@dataclass(frozen=True, slots=True)
class ConfigViolation:
    """Surcharge interdite : assouplissement, valeur verrouillée ou structure incohérente."""

    source: str
    path: str
    reason: str


@dataclass(frozen=True, slots=True)
class EffectiveConfiguration:
    """Configuration effective d'une UO, origine de chaque valeur feuille et verrous.

    `locks` : chemin verrouillé (valeur ou section) vers le fichier qui le verrouille.
    """

    values: Mapping[str, ConfigValue]
    origins: Mapping[str, str]
    locks: Mapping[str, str] = field(default_factory=dict)
    sources: tuple[str, ...] = ()  # fichiers fusionnés, de la base du produit vers la feuille

    def value(self, path: str) -> ConfigValue:
        """Valeur feuille, ou sous-arbre reconstitué pour une section. `KeyError` si absent."""
        if path in self.values:
            return self.values[path]
        prefix = f"{path}."
        subtree = {k[len(prefix) :]: v for k, v in self.values.items() if k.startswith(prefix)}
        if not subtree:
            raise KeyError(path)
        return _unflatten(subtree)

    def origin(self, path: str) -> str:
        """Fichier qui a fixé une valeur ; pour une section, le plus bas des fichiers qui y ont
        fixé une valeur (c'est là qu'il faudrait la modifier). `KeyError` si absent."""
        if path in self.origins:
            return self.origins[path]
        prefix = f"{path}."
        found = {source for leaf, source in self.origins.items() if leaf.startswith(prefix)}
        if not found:
            raise KeyError(path)
        rank = {source: index for index, source in enumerate(self.sources)}
        return max(sorted(found), key=lambda source: rank.get(source, -1))

    def locked_by(self, path: str) -> str | None:
        """Fichier qui verrouille `path`, directement ou par une section parente."""
        return next(
            (
                owner
                for lock, owner in self.locks.items()
                if path == lock or path.startswith(f"{lock}.")
            ),
            None,
        )

    def as_tree(self) -> dict[str, ConfigValue]:
        return _unflatten(self.values)


@dataclass(frozen=True, slots=True)
class Resolution:
    configuration: EffectiveConfiguration
    violations: tuple[ConfigViolation, ...]
    # Dernier fichier qui a effectivement modifié chaque valeur héritée.
    applied_overrides: Mapping[str, str] = field(default_factory=dict)


LOCKED_KEY = "locked"
REPLACE_KEY = "$replace"


def resolve_effective_configuration(
    base: Layer, chain: Sequence[Layer], policy: MergePolicy
) -> Resolution:
    """Fusionne la couche de base du produit puis les couches du groupe vers la feuille.

    La couche de base est librement surchargée par le groupe (c'est le client qui décide) ;
    seules ses valeurs verrouillées s'imposent. À partir du groupe, chaque stratégie de
    sécurité refuse les assouplissements. Complexité : O(F) pour F valeurs feuilles.
    """
    merger = _Merger(policy)
    merger.apply(base, enforce=False)
    for layer in chain:
        merger.apply(layer, enforce=True)
    return merger.result()


def _is_replace(value: ConfigValue) -> TypeGuard[Mapping[str, ConfigValue]]:
    return isinstance(value, Mapping) and set(value) == {REPLACE_KEY}


def _flatten(
    values: Mapping[str, ConfigValue], prefix: str = ""
) -> tuple[list[tuple[str, ConfigValue]], list[str], set[str]]:
    """Feuilles (chemin, valeur), chemins verrouillés déclarés et sections rencontrées."""
    leaves: list[tuple[str, ConfigValue]] = []
    locks: list[str] = []
    sections: set[str] = set()
    for key, value in values.items():
        if key == LOCKED_KEY and isinstance(value, list):
            locks.extend(f"{prefix}{item}" for item in value)
            continue
        path = f"{prefix}{key}"
        if isinstance(value, Mapping) and not _is_replace(value):
            sections.add(path)
            sub_leaves, sub_locks, sub_sections = _flatten(value, f"{path}.")
            leaves += sub_leaves
            locks += sub_locks
            sections |= sub_sections
        else:
            leaves.append((path, value))
    return leaves, locks, sections


def _unflatten(values: Mapping[str, ConfigValue]) -> dict[str, ConfigValue]:
    tree: dict[str, ConfigValue] = {}
    for path, value in values.items():
        *parents, leaf = path.split(".")
        node = tree
        for key in parents:
            # Le contrôle de structure garantit qu'un préfixe de chemin est toujours une section.
            node = cast("dict[str, ConfigValue]", node.setdefault(key, {}))
        node[leaf] = value
    return tree


def _is_number(value: ConfigValue) -> TypeGuard[int | float]:
    # NaN rend toute comparaison fausse : il passerait pour « pas plus lâche ». On le refuse,
    # comme l'infini, qui supprimerait un plafond.
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


class _RejectedError(Exception):
    """Surcharge refusée par une stratégie ; le message est la raison affichée."""


def _as_list(value: ConfigValue) -> list[ConfigValue]:
    if _is_replace(value):
        value = value[REPLACE_KEY]
    if not isinstance(value, list):
        raise _RejectedError(f"une liste est attendue, reçu {value!r}")
    return list(value)


def _appended(current: ConfigValue, proposed: ConfigValue) -> list[ConfigValue]:
    if _is_replace(proposed):
        return _as_list(proposed)
    merged = _as_list(current)
    merged += [item for item in _as_list(proposed) if item not in merged]
    return merged


def _growing_set(
    current: ConfigValue, proposed: ConfigValue, *, enforce: bool
) -> list[ConfigValue]:
    result = _appended(current, proposed)
    removed = [item for item in _as_list(current) if item not in result]
    if enforce and removed:
        raise _RejectedError(f"retire {removed} de la liste héritée (seul l'ajout est permis)")
    return result


def _bounded(
    current: ConfigValue, proposed: ConfigValue, strategy: MergeStrategy, *, enforce: bool
) -> ConfigValue:
    if not (_is_number(current) and _is_number(proposed)):
        raise _RejectedError(f"un nombre fini est attendu, reçu {proposed!r}")
    return _checked_bound(current, proposed, strategy, enforce=enforce)


def _checked_bound(
    current: float, proposed: float, strategy: MergeStrategy, *, enforce: bool
) -> float:
    looser = proposed < current if strategy is MergeStrategy.FLOOR else proposed > current
    if enforce and looser:
        label = {MergeStrategy.CEILING: "un plafond", MergeStrategy.FLOOR: "un plancher"}.get(
            strategy, "le budget du parent"
        )
        raise _RejectedError(f"assouplit {label} : {proposed} au lieu de {current} hérité")
    return proposed


def _combine(
    strategy: MergeStrategy, current: ConfigValue, proposed: ConfigValue, *, enforce: bool
) -> ConfigValue:
    if strategy is MergeStrategy.LIST_APPEND:
        return _appended(current, proposed)
    if strategy is MergeStrategy.GROWING_SET:
        return _growing_set(current, proposed, enforce=enforce)
    if strategy in {MergeStrategy.CEILING, MergeStrategy.FLOOR, MergeStrategy.BUDGET}:
        return _bounded(current, proposed, strategy, enforce=enforce)
    if strategy is MergeStrategy.FIXED and enforce and proposed != current:
        raise _RejectedError("remplace une valeur de sécurité héritée")
    if (
        strategy is MergeStrategy.STRICTER_APPROVAL
        and enforce
        and proposed != current
        and (current, proposed) != ("direct", "validation")
    ):
        raise _RejectedError("remplace la politique d'approbation héritée sans la renforcer")
    return _as_list(proposed) if _is_replace(proposed) else proposed


class _Merger:
    def __init__(self, policy: MergePolicy) -> None:
        self._policy = policy
        self._values: dict[str, ConfigValue] = {}
        self._origins: dict[str, str] = {}
        self._applied_overrides: dict[str, str] = {}
        self._sections: set[str] = set()
        self._locks: dict[str, str] = {}
        self._violations: list[ConfigViolation] = []
        self._free_sources: set[str] = set()
        self._sources: list[str] = []

    def apply(self, layer: Layer, *, enforce: bool) -> None:
        self._sources.append(layer.source)
        leaves, locks, sections = _flatten(layer.values)
        for path, proposed in leaves:
            try:
                self._merge_leaf(path, proposed, layer.source, enforce=enforce)
            except _RejectedError as rejected:
                self._violations.append(ConfigViolation(layer.source, path, str(rejected)))
        self._sections |= sections - self._conflicting_sections(sections, layer.source)
        self._locks.update(dict.fromkeys(locks, layer.source))
        # Seule la couche qui suit la base (le groupe) peut assouplir les valeurs par défaut
        # du produit ; pour les surcharges des UO, ce qui n'a pas été redéfini reste la règle.
        self._free_sources = set() if enforce else {layer.source}

    def _merge_leaf(self, path: str, proposed: ConfigValue, source: str, *, enforce: bool) -> None:
        if path in self._sections:
            raise _RejectedError("remplace une section par une valeur simple")
        lock_owner = self._lock_owner(path)
        if path not in self._values:
            if lock_owner is not None:
                raise _RejectedError(f"ajout sous une valeur verrouillée par {lock_owner}")
            self._values[path] = _as_list(proposed) if _is_replace(proposed) else proposed
            self._origins[path] = source
            return
        current = self._values[path]
        # Une valeur par défaut du produit n'est pas une règle du groupe : on peut l'assouplir.
        strict = enforce and self._origins[path] not in self._free_sources
        merged = _combine(self._policy.strategy_for(path), current, proposed, enforce=strict)
        if lock_owner is not None:
            if merged != current:
                raise _RejectedError(f"valeur verrouillée par {lock_owner}")
            return  # répéter un verrou ne change pas son origine
        if merged != current:
            self._applied_overrides[path] = source
        # Une couche qui répète la valeur héritée la revendique : l'origine affichée est
        # le fichier le plus bas qui la déclare, c'est là qu'il faudrait la modifier.
        self._values[path] = merged
        self._origins[path] = source

    def _lock_owner(self, path: str) -> str | None:
        """Fichier qui verrouille `path`, directement ou via une section parente."""
        return EffectiveConfiguration({}, {}, self._locks).locked_by(path)

    def _conflicting_sections(self, sections: set[str], source: str) -> set[str]:
        conflicts = {path for path in sections if path in self._values}
        self._violations += [
            ConfigViolation(source, path, "remplace une valeur simple par une section")
            for path in sorted(conflicts)
        ]
        return conflicts

    def result(self) -> Resolution:
        configuration = EffectiveConfiguration(
            dict(self._values), dict(self._origins), dict(self._locks), tuple(self._sources)
        )
        return Resolution(configuration, tuple(self._violations), dict(self._applied_overrides))

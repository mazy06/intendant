"""Tests d'architecture complémentaires à import-linter (équivalent ArchUnit).

Utilise grimp, la bibliothèque de graphe d'imports sur laquelle repose import-linter.
"""

from __future__ import annotations

import ast
import importlib
import inspect
import pkgutil
from typing import Protocol

import grimp
import pytest

ROOT = "plateforme"
CONTEXTS = frozenset({"organisation", "documents", "donnees", "connaissances", "gouvernance"})

pytestmark = pytest.mark.architecture


@pytest.fixture(scope="session")
def graph() -> grimp.ImportGraph:
    return grimp.build_graph(ROOT)


def _context_of(module: str) -> str | None:
    parts = module.split(".")
    if len(parts) > 1 and parts[0] == ROOT and parts[1] in CONTEXTS:
        return parts[1]
    return None


def _is_public_api(module: str, context: str) -> bool:
    public = f"{ROOT}.{context}.public"
    return module == public or module.startswith(f"{public}.")


def test_contexts_depend_on_each_other_only_through_public_api(graph: grimp.ImportGraph) -> None:
    """Un contexte n'importe un autre contexte que par son module `public`.

    Complexité : O(M + I) pour M modules et I imports directs.
    """
    violations = sorted(
        f"{importer} -> {imported}"
        for importer in graph.modules
        if (source := _context_of(importer)) is not None
        for imported in graph.find_modules_directly_imported_by(importer)
        if (target := _context_of(imported)) is not None
        and target != source
        and not _is_public_api(imported, target)
    )
    assert not violations, "Imports entre contextes hors API publique :\n" + "\n".join(violations)


def test_only_bootstrap_imports_infrastructure_of_another_package(graph: grimp.ImportGraph) -> None:
    """Les adaptateurs ne sont câblés que dans la racine de composition."""
    violations = []
    for importer in graph.modules:
        if importer.startswith(f"{ROOT}.bootstrap"):
            continue
        for imported in graph.find_modules_directly_imported_by(importer):
            parts = imported.split(".")
            is_infrastructure = len(parts) > 2 and parts[2] == "infrastructure"
            same_package = importer.split(".")[:2] == parts[:2]
            if is_infrastructure and not same_package:
                violations.append(f"{importer} -> {imported}")
    assert not violations, "Infrastructure importée hors bootstrap :\n" + "\n".join(
        sorted(violations)
    )


def _iter_port_modules() -> list[str]:
    package = importlib.import_module(ROOT)
    return [
        info.name
        for info in pkgutil.walk_packages(package.__path__, prefix=f"{ROOT}.")
        if info.name.endswith(".application.ports")
    ]


@pytest.mark.parametrize("module_name", _iter_port_modules())
def test_ports_are_protocols(module_name: str) -> None:
    """Chaque classe publique d'un module de ports est un typing.Protocol."""
    module = importlib.import_module(module_name)
    offenders = [
        name
        for name, obj in inspect.getmembers(module, inspect.isclass)
        if obj.__module__ == module_name
        and not name.startswith("_")
        and Protocol not in getattr(obj, "__mro__", ())
        and not getattr(obj, "_is_protocol", False)
    ]
    assert not offenders, f"Ports qui ne sont pas des Protocol dans {module_name} : {offenders}"


_FORBIDDEN_NAME_CALLS = frozenset({"print", "uuid4", "uuid1"})
_FORBIDDEN_ATTRIBUTE_CALLS = frozenset(
    {
        ("datetime", "now"),
        ("datetime", "utcnow"),
        ("datetime", "today"),
        ("date", "today"),
        ("uuid", "uuid4"),
        ("uuid", "uuid1"),
        ("random", "random"),
        ("time", "time"),
    }
)


def _forbidden_call_name(node: ast.Call) -> str | None:
    func = node.func
    if isinstance(func, ast.Name) and func.id in _FORBIDDEN_NAME_CALLS:
        return func.id
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        pair = (func.value.id, func.attr)
        if pair in _FORBIDDEN_ATTRIBUTE_CALLS:
            return ".".join(pair)
    return None


def test_domain_is_deterministic() -> None:
    """Le domaine est déterministe : pas de print, d'horloge, d'aléa ni d'uuid directs.

    L'heure et les identifiants sont fournis par le cas d'usage (Clock, IdGenerator injectés).
    """
    package = importlib.import_module(ROOT)
    violations = []
    for info in pkgutil.walk_packages(package.__path__, prefix=f"{ROOT}."):
        if ".domain" not in info.name or info.ispkg:
            continue
        source_file = inspect.getsourcefile(importlib.import_module(info.name))
        if source_file is None:
            continue
        with open(source_file, encoding="utf-8") as handle:
            tree = ast.parse(handle.read(), filename=source_file)
        violations.extend(
            f"{info.name}:{node.lineno} appelle {name}()"
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and (name := _forbidden_call_name(node)) is not None
        )
    assert not violations, "\n".join(violations)

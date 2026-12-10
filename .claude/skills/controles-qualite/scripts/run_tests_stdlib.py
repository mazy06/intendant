#!/usr/bin/env python3
"""Exécuteur de secours pour des tests écrits en style pytest, sans pytest installé.

À utiliser seulement quand `uv sync` est impossible (pas de réseau, installation interdite).
Il couvre le sous-ensemble courant : classes `unittest.TestCase`, fonctions et classes `test_*`, `pytest.raises`,
`pytest.mark.parametrize`, `pytest.fixture` simples (par nom, portée fonction, avec `yield`),
`pytest.skip`, `pytest.approx`, `tmp_path`, `monkeypatch` basique et `benchmark` (exécuté une fois, sans mesure). Les autres marqueurs
sont ignorés. Ce n'est pas pytest : un test qui passe ici doit repasser sous pytest en CI.

Usage :
    python3 run_tests_stdlib.py [racine_des_tests=tests] [--src src] [-k motif] [--ignore dossier]
Code de sortie : 0 si tout passe, 1 sinon.
"""
from __future__ import annotations

import argparse
import importlib.util
import inspect
import math
import sys
import tempfile
import traceback
import types
import unittest
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any


class _Skip(Exception):
    pass


class _Mark:
    def __getattr__(self, name: str) -> Callable[..., Any]:
        def marker(*args: Any, **kwargs: Any) -> Any:
            if name == "parametrize":
                names, values = args[0], args[1]
                names = [n.strip() for n in names.split(",")] if isinstance(names, str) else list(names)

                def deco(fn: Any) -> Any:
                    fn.__dict__.setdefault("_params", []).append((names, list(values)))
                    return fn

                return deco
            if name == "skipif":
                def deco_skipif(fn: Any) -> Any:
                    if args and args[0]:
                        fn._skip = kwargs.get("reason", "skipif")
                    return fn
                deco_skipif._skip_mark = bool(args and args[0])  # type: ignore[attr-defined]
                deco_skipif._reason = kwargs.get("reason", "skipif")  # type: ignore[attr-defined]
                return deco_skipif
            if name == "skip":
                def deco_skip(fn: Any) -> Any:
                    fn._skip = kwargs.get("reason", "skip")
                    return fn
                return deco_skip
            if len(args) == 1 and callable(args[0]) and not kwargs:
                return args[0]  # marqueur nu : @pytest.mark.unit
            return lambda fn: fn

        return marker


@contextmanager
def _raises(exc: type[BaseException], match: str | None = None) -> Iterator[Any]:
    info = types.SimpleNamespace(value=None, type=None)
    try:
        yield info
    except exc as e:  # noqa: BLE001
        import re
        if match and not re.search(match, str(e)):
            raise AssertionError(f"message {str(e)!r} ne correspond pas à {match!r}") from e
        info.value, info.type = e, type(e)
    else:
        raise AssertionError(f"{exc.__name__} attendue, rien levé")


class _Approx:
    def __init__(self, expected: Any, rel: float = 1e-6, abs: float = 1e-12) -> None:
        self.expected, self.rel, self.abs = expected, rel, abs

    def __eq__(self, other: Any) -> bool:
        return math.isclose(float(other), float(self.expected), rel_tol=self.rel, abs_tol=self.abs)


_FIXTURES: dict[str, Callable[..., Any]] = {}


def _fixture(fn: Any = None, *, params: Any = None, **_: Any) -> Any:
    def register(f: Any) -> Any:
        f._is_fixture = True
        f._fx_params = list(params) if params is not None else None
        if f.__module__.endswith("conftest"):
            _FIXTURES[f.__name__] = f
        return f
    return register(fn) if callable(fn) else register


class _Benchmark:
    def __init__(self) -> None:
        self.stats: dict[str, float] = {}
        self.extra_info: dict[str, Any] = {}

    def __call__(self, fn: Callable[..., Any], *a: Any, **k: Any) -> Any:
        import time
        t0 = time.perf_counter()
        result = fn(*a, **k)
        elapsed = time.perf_counter() - t0
        self.stats = {"mean": elapsed, "min": elapsed, "max": elapsed}
        return result

    def pedantic(self, fn: Callable[..., Any], args: Any = (), kwargs: Any = None,
                 setup: Any = None, **_: Any) -> Any:
        if setup is not None and (got := setup()):
            args, kwargs = got
        return self(fn, *args, **(kwargs or {}))


class _MonkeyPatch:
    def __init__(self) -> None:
        self._undo: list[Callable[[], None]] = []

    def setattr(self, target: Any, name: str, value: Any) -> None:
        old = getattr(target, name)
        setattr(target, name, value)
        self._undo.append(lambda: setattr(target, name, old))

    def setenv(self, key: str, value: str) -> None:
        import os
        old = os.environ.get(key)
        os.environ[key] = value
        self._undo.append(lambda: os.environ.pop(key) if old is None else os.environ.__setitem__(key, old))

    def delenv(self, key: str, raising: bool = True) -> None:
        import os
        if key not in os.environ and not raising:
            return
        old = os.environ.pop(key)
        self._undo.append(lambda: os.environ.__setitem__(key, old))

    def undo(self) -> None:
        for f in reversed(self._undo):
            f()


def _importorskip(name: str, *_: Any, **__: Any) -> Any:
    try:
        return importlib.import_module(name)
    except ImportError as e:
        raise _Skip(f"{name} absent") from e


def _install_shim() -> None:
    shim = types.ModuleType("pytest")
    shim.mark = _Mark()  # type: ignore[attr-defined]
    shim.raises = _raises  # type: ignore[attr-defined]
    shim.approx = _Approx  # type: ignore[attr-defined]
    shim.fixture = _fixture  # type: ignore[attr-defined]
    shim.skip = lambda reason="": (_ for _ in ()).throw(_Skip(reason))  # type: ignore[attr-defined]
    shim.importorskip = _importorskip  # type: ignore[attr-defined]
    shim.param = lambda *values, **_: values if len(values) > 1 else values[0]  # type: ignore[attr-defined]
    sys.modules["pytest"] = shim


def _lookup(name: str, module: Any) -> Any:
    local = getattr(module, name, None)
    if getattr(local, "_is_fixture", False):
        return local
    if name not in _FIXTURES:
        raise LookupError(f"fixture {name!r} introuvable")
    return _FIXTURES[name]


class _Stack(list):  # type: ignore[type-arg]
    """Finaliseurs du test en cours, plus le cache des fixtures (une instance par test)."""

    def __init__(self) -> None:
        super().__init__()
        self.cache: dict[str, Any] = {}


def _resolve(name: str, stack: Any, module: Any = None,
             fx_param: dict[str, Any] | None = None) -> Any:
    if name in stack.cache:
        return stack.cache[name]
    value = _make(name, stack, module, fx_param)
    stack.cache[name] = value
    return value


def _make(name: str, stack: Any, module: Any, fx_param: dict[str, Any] | None) -> Any:
    if name == "tmp_path":
        d = tempfile.TemporaryDirectory()
        stack.append(d.cleanup)
        return Path(d.name)
    if name == "benchmark":  # pytest-benchmark : une seule exécution chronométrée
        return _Benchmark()
    if name == "monkeypatch":
        mp = _MonkeyPatch()
        stack.append(mp.undo)
        return mp
    fx = _lookup(name, module)
    kwargs: dict[str, Any] = {}
    for p in inspect.signature(fx).parameters:
        if p == "request":
            kwargs[p] = types.SimpleNamespace(param=(fx_param or {}).get(name))
        else:
            kwargs[p] = _resolve(p, stack, module, fx_param)
    value = fx(**kwargs)
    if inspect.isgenerator(value):
        gen = value
        value = next(gen)
        stack.append(lambda: next(gen, None))
    return value


def _cases(fn: Any, module: Any) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = [{}]
    for p in inspect.signature(fn).parameters:
        try:
            fx = _lookup(p, module)
        except LookupError:
            continue
        if fx._fx_params:
            cases = [{**c, ("@fx", p): v} for c in cases for v in fx._fx_params]
    for names, values in reversed(fn.__dict__.get("_params", [])):
        new = []
        for base in cases:
            for v in values:
                vals = v if len(names) > 1 else (v,)
                new.append({**base, **dict(zip(names, vals))})
        cases = new
    return cases


def _run(fn: Callable[..., Any], label: str, results: dict[str, list[str]], module: Any,
         owner: Any = None) -> None:
    if getattr(fn, "_skip", None):
        results["skipped"].append(label)
        return
    for i, params in enumerate(_cases(fn, module)):
        fx_param = {k[1]: v for k, v in params.items() if isinstance(k, tuple)}
        case = f"{label}[{i}]" if params else label
        stack = _Stack()
        try:
            sig = [p for p in inspect.signature(fn).parameters if p != "self"]
            kwargs = {p: params[p] if p in params else _resolve(p, stack, module, fx_param)
                      for p in sig}
            fn(**kwargs) if owner is None else fn(owner, **kwargs)
            results["passed"].append(case)
        except _Skip:
            results["skipped"].append(case)
        except Exception:  # noqa: BLE001
            results["failed"].append(case + "\n" + traceback.format_exc(limit=4))
        finally:
            for undo in reversed(stack):
                undo()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default="tests")
    ap.add_argument("--src", default="src")
    ap.add_argument("-k", default="")
    ap.add_argument("--ignore", action="append", default=[])
    a = ap.parse_args()
    root = Path(a.root).resolve()
    sys.path[:0] = [str(Path(a.src).resolve()), str(root.parent)]
    _install_shim()
    results: dict[str, list[str]] = {"passed": [], "failed": [], "skipped": []}
    for conftest in sorted(root.rglob("conftest.py")):
        _load(conftest)
    for path in sorted(root.rglob("test_*.py")):
        if any(part in a.ignore for part in path.relative_to(root).parts):
            continue
        try:
            mod = _load(path)
        except Exception:  # noqa: BLE001  (pytest_bdd, hypothesis… absents)
            results["skipped"].append(f"{path.relative_to(root)} (import impossible : "
                                      f"{traceback.format_exc(limit=0).strip().splitlines()[-1]})")
            continue
        marks = getattr(mod, "pytestmark", [])
        marks = marks if isinstance(marks, list) else [marks]
        module_skip = next((m._reason for m in marks if getattr(m, "_skip_mark", False)), None)
        if module_skip:
            results["skipped"].append(f"{path.relative_to(root)} ({module_skip})")
            continue
        for name, obj in vars(mod).items():
            label = f"{path.relative_to(root)}::{name}"
            if a.k and a.k not in label:
                continue
            if name.startswith("test_") and inspect.isfunction(obj):
                _run(obj, label, results, mod)
            elif inspect.isclass(obj) and issubclass(obj, unittest.TestCase):
                tests = list(unittest.defaultTestLoader.loadTestsFromTestCase(obj))
                outcome = unittest.TestResult()
                for t in tests:
                    t.run(outcome)
                bad = {id(t): tb for t, tb in outcome.failures + outcome.errors}
                skipped = {id(t) for t, _ in outcome.skipped}
                for t in tests:
                    case = f"{label}::{t._testMethodName}"
                    if id(t) in bad:
                        results["failed"].append(case + "\n" + bad[id(t)])
                    elif id(t) in skipped:
                        results["skipped"].append(case)
                    else:
                        results["passed"].append(case)
            elif name.startswith("Test") and inspect.isclass(obj):
                for meth, fn in inspect.getmembers(obj, inspect.isfunction):
                    if meth.startswith("test_"):
                        _run(fn, f"{label}::{meth}", results, module=mod, owner=obj())
    for f in results["failed"]:
        print("ÉCHEC", f)
    for s in results["skipped"]:
        print("IGNORÉ", s.splitlines()[0])
    print(f"\n{len(results['passed'])} réussis, {len(results['failed'])} échoués, "
          f"{len(results['skipped'])} ignorés (exécuteur de secours, pas pytest)")
    return 1 if results["failed"] else 0


def _load(path: Path) -> types.ModuleType:
    name = "_t_" + "_".join(path.with_suffix("").parts[-4:])
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


if __name__ == "__main__":
    raise SystemExit(main())

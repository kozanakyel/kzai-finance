"""Deprecated import path: ``ai.btc`` moved to ``ai.crowd`` (two-layer split, 2026-11).

Importing anything under ``ai.btc`` still works for one release and warns once; the
module objects are the new ones, so there is exactly one copy of every class.
Delete this package after the next release.
"""
from __future__ import annotations

import importlib
import importlib.abc
import importlib.util
import sys
import warnings

_OLD = "ai.btc"
_MAP = {'ai.btc': 'ai.crowd', 'ai.btc.news': 'ai.market.news'}


def _target(name: str) -> str:
    for old, new in sorted(_MAP.items(), key=lambda kv: -len(kv[0])):
        if name == old or name.startswith(old + "."):
            return new + name[len(old):]
    raise ImportError(name)


class _Loader(importlib.abc.Loader):
    def __init__(self, target: str) -> None:
        self.target = target

    def create_module(self, spec):
        return importlib.import_module(self.target)   # the real module object is reused

    def exec_module(self, module) -> None:
        return None


class _Finder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == _OLD or not fullname.startswith(_OLD + "."):
            return None
        new = _target(fullname)
        warnings.warn(f"{fullname} moved to {new}; the old path goes away next release",
                      DeprecationWarning, stacklevel=2)
        return importlib.util.spec_from_loader(fullname, _Loader(new), is_package=True)


if not any(isinstance(f, _Finder) for f in sys.meta_path):
    sys.meta_path.insert(0, _Finder())

warnings.warn(f"{_OLD} moved to {_MAP[_OLD]}; the old path goes away next release",
              DeprecationWarning, stacklevel=2)
_pkg = importlib.import_module(_MAP[_OLD])
__all__ = getattr(_pkg, "__all__", [])
globals().update({k: getattr(_pkg, k) for k in __all__})
__path__ = []   # a namespace-less package: every submodule resolves through the finder

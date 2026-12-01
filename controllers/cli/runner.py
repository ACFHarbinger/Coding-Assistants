"""Tiny helpers shared by the control dispatchers (standalone: no cross-package imports)."""

from __future__ import annotations

import importlib
import inspect
import sys
from typing import Any


def import_target(target: str) -> Any:
    """Resolve ``"package.module:attr"`` to the attribute (same contract as
    ``pipeline.src.core.registry.import_target``, copied so control keeps its own path setup)."""
    if ":" not in target:
        raise ValueError(f"target must be 'module:attr', got {target!r}")
    module_name, attr = target.split(":", 1)
    obj: Any = importlib.import_module(module_name)
    for part in attr.split("."):
        obj = getattr(obj, part)
    return obj


def call_main(target: str, argv: list[str], prog: str) -> int:
    """Call ``main(argv)``; a ``main()`` without parameters gets ``sys.argv`` instead."""
    fn = import_target(target)
    if inspect.signature(fn).parameters:
        rc = fn(argv)
    else:
        saved = sys.argv
        sys.argv = [prog, *argv]
        try:
            rc = fn()
        finally:
            sys.argv = saved
    return int(rc or 0)

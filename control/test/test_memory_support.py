"""Helpers the memory tests share (no tests here).

The memory worker needs numpy, onnxruntime, tokenizers and sqlite-vec. Tests that need it are
skipped when the worker's interpreter (``CA_WORKER_PYTHON``, else the repo ``.venv``) cannot
import them, and the MiniLM tests also when the model is missing. The model is read, never
copied, from ``CA_MEMORY_MODEL_DIR`` or the Rust app's cache under
``~/.coding-assistants/models/fastembed``.
"""

from __future__ import annotations

import functools
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents import events, workers

WORKER_IMPORTS = "import numpy, onnxruntime, tokenizers, sqlite_vec"
FASTEMBED_REPO_DIR = "models--Qdrant--all-MiniLM-L6-v2-onnx"  # the worker's embedder.py (imports numpy)


@functools.cache
def worker_ready() -> str | None:
    """None when the memory worker can run here, else why not."""
    try:
        done = subprocess.run([workers.python_command(), "-c", WORKER_IMPORTS],
                              capture_output=True, timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"memory worker interpreter cannot run ({type(exc).__name__}); set CA_WORKER_PYTHON"
    if done.returncode != 0:
        return "memory worker interpreter lacks numpy/onnxruntime/tokenizers/sqlite-vec; set CA_WORKER_PYTHON"
    return None


def model_dir() -> Path | None:
    explicit = os.environ.get("CA_MEMORY_MODEL_DIR", "").strip()
    found = Path(explicit) if explicit else Path.home() / ".coding-assistants" / "models" / "fastembed"
    flat = all((found / name).is_file() for name in ("model.onnx", "tokenizer.json", "tokenizer_config.json"))
    if (found / FASTEMBED_REPO_DIR).is_dir() or flat:
        return found
    return None


def needs_worker(test):
    reason = worker_ready()
    return unittest.skip(reason)(test) if reason else test


def needs_model(test):
    reason = worker_ready() or (None if model_dir() else "cached MiniLM model not found; set CA_MEMORY_MODEL_DIR")
    return unittest.skip(reason)(test) if reason else test


class MemoryHome(unittest.TestCase):
    """A fresh ``CA_HOME`` and event log per test; ``EMBEDDER`` picks the worker's embedder."""

    EMBEDDER = "test-hash"

    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-memory-test-")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "hub"
        env = {"CA_HOME": str(self.home), "CA_MEMORY_EMBEDDER": self.EMBEDDER}
        found = model_dir()
        if found is not None:
            env["CA_MEMORY_MODEL_DIR"] = str(found)
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        events.reset()

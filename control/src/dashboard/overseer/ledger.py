"""Model lock as a ledger. Hashing is explicit and one file at a time."""

from __future__ import annotations

import hashlib

from src.dashboard.scope import load_lock, models_root
from src.shared.errors import JobError


def ledger_rows(root=None) -> dict:
    base = root or models_root()
    rows = []
    models = load_lock().get("models") or {}
    for key in sorted(models):
        meta = models[key] if isinstance(models[key], dict) else {}
        present = False
        size_matches = False
        path = None
        if ".." not in key.split("/"):
            path = (base / key).resolve()
            try:
                path.relative_to(base)
                present = path.is_file()
            except ValueError:
                present = False
                path = None
        expected = meta.get("size")
        if present and isinstance(expected, int):
            size_matches = path.stat().st_size == expected
        rows.append(
            {
                "key": key,
                "license": str(meta.get("license") or ""),
                "size": expected if isinstance(expected, int) else None,
                "sha256": str(meta.get("sha256") or ""),
                "present": present,
                "size_matches": size_matches,
            }
        )
    return {"models_root": str(base), "rows": rows}


def hash_model(key: str, root=None) -> dict:
    if not isinstance(key, str) or not key or ".." in key.split("/"):
        raise JobError("unknown model")
    models = load_lock().get("models") or {}
    meta = models.get(key)
    if not isinstance(meta, dict):
        raise JobError("unknown model", 404)
    base = root or models_root()
    path = (base / key).resolve()
    try:
        path.relative_to(base)
    except ValueError as exc:
        raise JobError("unknown model", 404) from exc
    if not path.is_file():
        return {"key": key, "sha256": "", "matches": False, "present": False}
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    actual = digest.hexdigest()
    expected = str(meta.get("sha256") or "").lower()
    return {"key": key, "sha256": actual, "matches": actual == expected, "present": True}

"""Loaders for ``pipeline/configs/``. Validation only; no I/O beyond the files.

Each loader returns plain dicts after checking the few invariants the plan
makes hard requirements: ``paid_tier`` defaults to false and must be a bool,
the research candidate list can never be read as the allowlist, an empty
Reddit category cannot start, and the primary model family must resolve to a
``models.lock.json`` checkpoint key.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from rogue_play_pipeline import CONFIG_DIR, MODELS_LOCK, PIPELINE_LOCK

SOURCES_PATH = CONFIG_DIR / "sources.yaml"
MODELS_PATH = CONFIG_DIR / "models.yaml"
STORAGE_PATH = CONFIG_DIR / "storage.yaml"
GPU_PATH = CONFIG_DIR / "gpu.yaml"
FORBIDDEN_SOURCE_KEY = "research_candidates"
_ENV = re.compile(r"\$\{([A-Z0-9_]+)(?::-([^}]*))?\}")


class ConfigError(ValueError):
    """A config file is malformed or breaks a plan invariant."""


def load_yaml(path: Path | str) -> Any:
    path = Path(path)
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError(f"{path}: not found") from None
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path}: {exc}") from None


def _contains_key(node: Any, key: str) -> bool:
    if isinstance(node, Mapping):
        return key in node or any(_contains_key(v, key) for v in node.values())
    if isinstance(node, list):
        return any(_contains_key(v, key) for v in node)
    return False


def sources_from_mapping(doc: Any, where: str = "sources.yaml") -> dict:
    if _contains_key(doc, FORBIDDEN_SOURCE_KEY):
        raise ConfigError(
            f"{where}: contains '{FORBIDDEN_SOURCE_KEY}'; that is the owner-review "
            "candidate list under pipeline/docs/research/, not the crawl allowlist")
    if not isinstance(doc, Mapping) or not isinstance(doc.get("sources"), Mapping):
        raise ConfigError(f"{where}: needs a 'sources' mapping")
    out: dict[str, dict] = {}
    for name, block in doc["sources"].items():
        if not isinstance(block, Mapping):
            raise ConfigError(f"{where}: source {name} must be a mapping")
        block = dict(block)
        if not block.get("adapter"):
            raise ConfigError(f"{where}: source {name} has no adapter")
        if not block.get("rate"):
            raise ConfigError(f"{where}: source {name} has no rate note")
        paid = block.setdefault("paid_tier", False)
        if not isinstance(paid, bool):
            raise ConfigError(f"{where}: source {name}: paid_tier must be true or false")
        if not block.get("paid_tier_notes"):
            raise ConfigError(f"{where}: source {name} needs paid_tier_notes")
        style = block.setdefault("style_filter", False)
        if not isinstance(style, bool):
            raise ConfigError(f"{where}: source {name}: style_filter must be true or false")
        needs_creds = block.setdefault("requires_credentials", False)
        if not isinstance(needs_creds, bool):
            raise ConfigError(
                f"{where}: source {name}: requires_credentials must be true or false")
        interval = block.get("interval_s")
        if interval is not None and (
                isinstance(interval, bool) or not isinstance(interval, (int, float))
                or interval <= 0):
            raise ConfigError(f"{where}: source {name}: interval_s must be a positive number")
        categories = block.get("categories")
        if categories is not None and (not isinstance(categories, Mapping) or not all(
                isinstance(v, list) for v in categories.values())):
            raise ConfigError(f"{where}: source {name}: categories must map names to lists")
        out[str(name)] = block
    return out


def load_sources(path: Path | str = SOURCES_PATH) -> dict:
    return sources_from_mapping(load_yaml(path), str(path))


def startable(sources: Mapping[str, Mapping], source: str, category: str | None = None
              ) -> tuple[bool, str]:
    """Whether a crawl of ``source`` may start, with the reason when it may not.

    A Reddit crawl needs a non-empty category (§6.1). Other sources are
    startable here; the §10.4 ``requires_active`` check is the character
    module's (issue #145).
    """
    block = sources.get(source)
    if block is None:
        return False, f"{source}: not an allowlisted source"
    categories = block.get("categories")
    if categories is not None:
        if category is None:
            return False, f"{source}: a category is required"
        names = categories.get(category)
        if names is None:
            return False, f"{source}: unknown category {category}"
        if not names:
            return False, f"{source}: category {category} is empty; the owner fills it"
    return True, "ok"


def load_models(path: Path | str = MODELS_PATH, lock_path: Path | str = MODELS_LOCK) -> dict:
    doc = load_yaml(path)
    if not isinstance(doc, Mapping) or not isinstance(doc.get("families"), Mapping):
        raise ConfigError(f"{path}: needs a 'families' mapping")
    primary = doc.get("primary")
    if primary not in doc["families"]:
        raise ConfigError(f"{path}: primary {primary!r} is not a family")
    lock = json.loads(Path(lock_path).read_text(encoding="utf-8"))
    known = set((lock.get("models") or {}).keys())
    for name, family in doc["families"].items():
        for key in ("checkpoint_key", "trainer", "resolution", "caption_style", "workflow_family"):
            if key not in family:
                raise ConfigError(f"{path}: family {name} lacks {key}")
        if family["checkpoint_key"] not in known:
            raise ConfigError(
                f"{path}: family {name}: {family['checkpoint_key']} is not pinned in {lock_path}")
    return dict(doc)


def expand(value: str, env: Mapping[str, str] | None = None) -> str:
    """``${NAME:-default}`` expansion plus ``~``; no shell is involved."""
    env = os.environ if env is None else env

    def sub(match: re.Match) -> str:
        name, default = match.group(1), match.group(2)
        return env.get(name) if env.get(name) not in (None, "") else (default or "")

    return os.path.expanduser(_ENV.sub(sub, value))


def load_storage(path: Path | str = STORAGE_PATH, env: Mapping[str, str] | None = None) -> dict:
    doc = load_yaml(path)
    if not isinstance(doc, Mapping) or not isinstance(doc.get("roots"), Mapping):
        raise ConfigError(f"{path}: needs a 'roots' mapping")
    roots = {}
    for tier in ("hot", "cold"):
        raw = doc["roots"].get(tier)
        if not raw:
            raise ConfigError(f"{path}: roots.{tier} is required")
        resolved = Path(expand(str(raw), env))
        if not resolved.is_absolute():
            raise ConfigError(f"{path}: roots.{tier} must resolve to an absolute path")
        if resolved == resolved.anchor or resolved.parent == resolved:
            raise ConfigError(f"{path}: roots.{tier} may not be a filesystem root")
        roots[tier] = resolved
    guards = doc.get("guards") or {}
    min_free = guards.get("min_free_gb") or {}
    for tier in ("hot", "cold"):
        if not isinstance(min_free.get(tier), (int, float)) or min_free[tier] <= 0:
            raise ConfigError(f"{path}: guards.min_free_gb.{tier} must be a positive number")
    out = dict(doc)
    out["roots"] = roots
    return out


def load_gpu(path: Path | str = GPU_PATH) -> dict:
    doc = load_yaml(path)
    if not isinstance(doc, Mapping) or not isinstance(doc.get("placement"), Mapping):
        raise ConfigError(f"{path}: needs a 'placement' mapping")
    placement = doc["placement"]
    for key in ("exclusive_default", "allow_mixed_default"):
        if not isinstance(placement.get(key), bool):
            raise ConfigError(f"{path}: placement.{key} must be true or false")
    procs = placement.get("ddp_default_processes")
    if not isinstance(procs, int) or procs < 1:
        raise ConfigError(f"{path}: placement.ddp_default_processes must be a positive integer")
    return dict(doc)


def load_pipeline_lock(path: Path | str = PIPELINE_LOCK) -> dict:
    """Load and validate pipeline.lock.json.

    Rejects any entry missing: source, version or commit, licence.
    sha256 may be null when sha256_pending is true; otherwise it must be a SHA-256 digest.
    """
    path = Path(path)
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError(f"{path}: not found") from None
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{path}: invalid JSON: {exc}") from None

    if not isinstance(doc, Mapping):
        raise ConfigError(f"{path}: must be a JSON object")
    if "entries" not in doc or not isinstance(doc.get("entries"), Mapping):
        raise ConfigError(f"{path}: must have an 'entries' mapping")

    required_fields = ("source", "version", "license")
    for name, entry in doc["entries"].items():
        if not isinstance(entry, Mapping):
            raise ConfigError(f"{path}: entry {name!r} must be a mapping")
        for field in required_fields:
            if field not in entry:
                raise ConfigError(
                    f"{path}: entry {name!r} is missing required field '{field}'")
            if not isinstance(entry[field], str) or not entry[field].strip():
                raise ConfigError(
                    f"{path}: entry {name!r} field '{field}' must be a nonempty string")
        sha256 = entry.get("sha256")
        sha256_pending = entry.get("sha256_pending", False)
        if sha256 is None and sha256_pending is not True:
            raise ConfigError(
                f"{path}: entry {name!r} has null sha256 but sha256_pending is not true")
        if sha256 is not None and (
            not isinstance(sha256, str) or re.fullmatch(r"[0-9a-fA-F]{64}", sha256) is None
        ):
            raise ConfigError(f"{path}: entry {name!r} sha256 must be a 64-character hex digest")
    return dict(doc)

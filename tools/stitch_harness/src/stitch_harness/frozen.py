"""Hook for evaluation clips that live on the owner's machine.

The final-roadmap amendment on issue #137 says to freeze evaluation clips
before any tuning, including a flat-background pan, a zoom and a moving
foreground subject, and to collect ratings from day one.

Those clips are not in this repository. Point ``ROGUE_PLAY_STITCH_FROZEN``
at a directory the owner keeps locally::

    $ROGUE_PLAY_STITCH_FROZEN/
      manifest.json
      clips/<id>/...
      known-bad/duplicated-torso.png
      known-bad/torn-face.png
      ratings/verdicts.jsonl

CI never sets that variable. :func:`load_frozen` then reports the set as
unavailable, and the synthetic suite still runs. A present but incomplete
manifest is reported; it is not treated as a CI failure by the self-check.

Do not regenerate a frozen clip to chase a metric. The manifest's
``frozen_on`` date is the record that tuning started after the set existed.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from .cases import HarnessError

SCHEMA_FROZEN = "rp-frozen-eval@1"
FROZEN_ENV = "ROGUE_PLAY_STITCH_FROZEN"

# Kinds the amendment names. A frozen set is incomplete until all three exist.
REQUIRED_KINDS = ("flat_background_pan", "zoom", "moving_foreground")


@dataclass(frozen=True)
class FrozenClip:
    clip_id: str
    kind: str
    path: Path
    sha256: str | None
    present: bool
    note: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.clip_id,
            "kind": self.kind,
            "path": str(self.path),
            "sha256": self.sha256,
            "present": self.present,
            "note": self.note,
        }


@dataclass
class FrozenEval:
    available: bool
    reason: str
    root: Path | None = None
    frozen_on: str | None = None
    clips: list[FrozenClip] = field(default_factory=list)
    ratings_path: Path | None = None
    ratings_present: bool = False
    known_bad_root: Path | None = None
    missing_kinds: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return self.available and not self.missing_kinds and not self.errors

    def to_dict(self) -> dict[str, object]:
        return {
            "schema": SCHEMA_FROZEN,
            "available": self.available,
            "complete": self.complete,
            "reason": self.reason,
            "root": None if self.root is None else str(self.root),
            "frozen_on": self.frozen_on,
            "missing_kinds": list(self.missing_kinds),
            "errors": list(self.errors),
            "ratings_present": self.ratings_present,
            "ratings_path": None if self.ratings_path is None else str(self.ratings_path),
            "known_bad_root": None if self.known_bad_root is None else str(self.known_bad_root),
            "clips": [clip.to_dict() for clip in self.clips],
        }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def _resolve(root: Path, relative: str) -> Path:
    path = Path(relative)
    if path.is_absolute():
        raise HarnessError(f"frozen paths must be relative to the manifest root, got {relative!r}")
    return root / path


def load_frozen(root: Path | None = None, *, env: str = FROZEN_ENV) -> FrozenEval:
    """Load a frozen manifest, or report that the owner's set is not on this machine."""
    if root is None:
        raw = os.environ.get(env, "").strip()
        if not raw:
            return FrozenEval(
                available=False,
                reason=(
                    f"{env} is unset. Synthetic CI cases still run. "
                    "Frozen clips and owner ratings stay on the owner's machine."
                ),
            )
        root = Path(raw)
    if not root.is_dir():
        return FrozenEval(
            available=False,
            root=root,
            reason=f"frozen root {root} is not a directory",
        )
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        return FrozenEval(
            available=False,
            root=root,
            reason=f"{manifest_path} is missing",
        )
    try:
        raw_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HarnessError(f"{manifest_path}: {exc}") from exc
    if not isinstance(raw_manifest, dict):
        raise HarnessError(f"{manifest_path}: manifest must be an object")
    if raw_manifest.get("schema") != SCHEMA_FROZEN:
        raise HarnessError(f"{manifest_path}: schema must be {SCHEMA_FROZEN}")
    frozen_on = raw_manifest.get("frozen_on")
    if not isinstance(frozen_on, str) or not frozen_on:
        raise HarnessError(f"{manifest_path}: frozen_on is required (YYYY-MM-DD)")
    clips_raw = raw_manifest.get("clips")
    if not isinstance(clips_raw, list):
        raise HarnessError(f"{manifest_path}: clips must be a list")
    errors: list[str] = []
    clips: list[FrozenClip] = []
    seen_kinds: set[str] = set()
    for index, item in enumerate(clips_raw):
        if not isinstance(item, dict):
            errors.append(f"clips[{index}] is not an object")
            continue
        clip_id = str(item.get("id") or "")
        kind = str(item.get("kind") or "")
        rel = item.get("path")
        if not clip_id or not kind or not isinstance(rel, str):
            errors.append(f"clips[{index}] needs id, kind and path")
            continue
        try:
            path = _resolve(root, rel)
        except HarnessError as exc:
            errors.append(str(exc))
            continue
        present = path.exists()
        digest: str | None = None
        recorded = item.get("sha256")
        if present and path.is_file():
            digest = _sha256(path)
            if isinstance(recorded, str) and recorded and recorded != digest:
                errors.append(f"{clip_id}: sha256 does not match the file")
        elif not present:
            errors.append(f"{clip_id}: {path} is missing")
        seen_kinds.add(kind)
        clips.append(
            FrozenClip(
                clip_id=clip_id,
                kind=kind,
                path=path,
                sha256=digest if digest is not None else (recorded if isinstance(recorded, str) else None),
                present=present,
                note=str(item.get("note") or ""),
            )
        )
    missing = [kind for kind in REQUIRED_KINDS if kind not in seen_kinds]
    ratings_rel = raw_manifest.get("ratings")
    ratings_path: Path | None = None
    ratings_present = False
    if isinstance(ratings_rel, str) and ratings_rel:
        try:
            ratings_path = _resolve(root, ratings_rel)
            ratings_present = ratings_path.is_file()
            if not ratings_present:
                errors.append(f"ratings file {ratings_path} is missing")
        except HarnessError as exc:
            errors.append(str(exc))
    known_rel = raw_manifest.get("known_bad_dir", "known-bad")
    known_root: Path | None = None
    if isinstance(known_rel, str) and known_rel:
        try:
            known_root = _resolve(root, known_rel)
        except HarnessError as exc:
            errors.append(str(exc))
    reason = "frozen manifest loaded"
    if missing:
        reason = "frozen manifest is missing required kinds: " + ", ".join(missing)
    elif errors:
        reason = "frozen manifest loaded with errors"
    return FrozenEval(
        available=True,
        reason=reason,
        root=root,
        frozen_on=frozen_on,
        clips=clips,
        ratings_path=ratings_path,
        ratings_present=ratings_present,
        known_bad_root=known_root,
        missing_kinds=missing,
        errors=errors,
    )

"""Output naming ({stem}_stitch{N}) and output-root guards for stitch jobs (#199).

Implements the Round 10 contract (``docs/planning/extract-stitch-desk-contract.md``):
  - Output filename: ``{stem}_stitch{N}.png`` (or ``.gif`` for ``mode="gif"``),
    where ``N`` is the lowest unused positive integer in ``out_dir``
    (e.g. if 1..5 and 7..12 exist, next is 6). Never overwrites existing files.
  - Panorama sidecar: ``{stem}_stitch{N}_poses.json`` alongside the output PNG.
  - Default output root: ``$ROGUE_PLAY_DATA/stitch`` (default ``~/RoguePlay-Data/stitch``).
  - Hard refusals: never writes into ``~/Downloads/Data``,
    ``Rogue-Play-Datasets/Outfits``, or the repo's ``game/`` tree.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
_FORBIDDEN_SUBPATHS: tuple[tuple[str, ...], ...] = (
    ("Rogue-Play-Datasets", "Outfits"),
)
_SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_stem(stem: str) -> str:
    """Normalise a user-supplied output stem to a single safe filename prefix."""
    raw = (stem or "").strip()
    if not raw:
        raise ValueError("stem must be a non-empty string")
    if "/" in raw or "\\" in raw or raw in (".", "..") or "\x00" in raw:
        raise ValueError(f"stem {stem!r} must not contain path separators or traversal")
    cleaned = _SAFE_STEM_RE.sub("_", raw).strip("._-")
    if not cleaned:
        raise ValueError(f"stem {stem!r} contains no valid filename characters")
    return cleaned


def normalize_extension(ext: str) -> str:
    """Return a lowercase extension with leading dot (e.g. '.png', '.gif')."""
    raw = (ext or "").strip().lower()
    if not raw:
        raise ValueError("extension must be non-empty")
    if not raw.startswith("."):
        raw = "." + raw
    return raw


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def validate_output_dir(
    out_dir: Path | str,
    *,
    repo_root: Path | None = None,
    home_dir: Path | None = None,
) -> Path:
    """Validate that ``out_dir`` is not one of the forbidden output roots."""
    resolved = Path(os.path.expanduser(str(out_dir))).resolve()
    home = (home_dir or Path.home()).resolve()
    repo = (repo_root or _REPO_ROOT).resolve()

    # 1. Never write to ~/Downloads/Data
    downloads_data = home / "Downloads" / "Data"
    if _is_within(resolved, downloads_data):
        raise ValueError(f"refusing to write stitch output under read-only dataset dir: {resolved}")

    # 2. Never write to .../Rogue-Play-Datasets/Outfits (anywhere on disk)
    parts = resolved.parts
    for seq in _FORBIDDEN_SUBPATHS:
        seq_len = len(seq)
        for idx in range(len(parts) - seq_len + 1):
            if parts[idx : idx + seq_len] == seq:
                raise ValueError(
                    f"refusing to write stitch output under read-only dataset dir: {resolved}"
                )

    # 3. Never write into repo's game/ directory
    game_dir = repo / "game"
    if _is_within(resolved, game_dir):
        raise ValueError(f"refusing to write stitch output inside game/: {resolved}")

    return resolved


def resolve_output_dir(
    out_dir: Path | str | None = None,
    *,
    env: Mapping[str, str] | None = None,
    repo_root: Path | None = None,
    home_dir: Path | None = None,
) -> Path:
    """Resolve and validate the stitch output directory.

    Defaults to ``$ROGUE_PLAY_DATA/stitch`` (or ``~/RoguePlay-Data/stitch``).
    """
    env_map = os.environ if env is None else env
    if out_dir is None or not str(out_dir).strip():
        data_root = env_map.get("ROGUE_PLAY_DATA", "").strip()
        base = Path(os.path.expanduser(data_root)) if data_root else (home_dir or Path.home()) / "RoguePlay-Data"
        candidate = base / "stitch"
    else:
        candidate = Path(os.path.expanduser(str(out_dir).strip()))
    return validate_output_dir(candidate, repo_root=repo_root, home_dir=home_dir)


def _taken_stitch_numbers(out_dir: Path, stem: str, ext: str) -> set[int]:
    """Scan ``out_dir`` for existing ``{stem}_stitch{N}{ext}`` files and return taken N values."""
    taken: set[int] = set()
    if not out_dir.is_dir():
        return taken
    prefix_norm = os.path.normcase(f"{stem}_stitch")
    ext_norm = os.path.normcase(ext)
    pattern = re.compile(rf"^{re.escape(prefix_norm)}(\d+){re.escape(ext_norm)}$")
    for entry in out_dir.iterdir():
        m = pattern.match(os.path.normcase(entry.name))
        if m:
            num = int(m.group(1))
            if num >= 1:
                taken.add(num)
    return taken


def next_stitch_path(
    out_dir: Path | str,
    stem: str,
    ext: str = ".png",
) -> tuple[Path, int]:
    """Return ``(out_dir / f'{stem}_stitch{N}{ext}', N)`` for the lowest unused ``N >= 1``.

    Follows the Image-Toolkit Merge-tab gap rule: if ``1..5`` and ``7..12``
    exist, returns ``N = 6``. Never returns a path that already exists on disk.
    """
    directory = Path(out_dir)
    clean_stem = sanitize_stem(stem)
    norm_ext = normalize_extension(ext)
    taken = _taken_stitch_numbers(directory, clean_stem, norm_ext)
    n = 1
    while n in taken or (directory / f"{clean_stem}_stitch{n}{norm_ext}").exists():
        n += 1
    return directory / f"{clean_stem}_stitch{n}{norm_ext}", n


def poses_sidecar_path(output_path: Path | str) -> Path:
    """Return the non-overwriting v0 ``poses.json`` sidecar path for a stitched panorama."""
    out = Path(output_path)
    return out.with_name(f"{out.stem}_poses.json")


def match_graph_sidecar_path(output_path: Path | str) -> Path:
    """Return the non-overwriting ``match_graph.json`` sidecar path next to ``poses.json``."""
    out = Path(output_path)
    return out.with_name(f"{out.stem}_match_graph.json")


def adjustments_sidecar_path(output_path: Path | str) -> Path:
    """Return the non-overwriting ``adjustments.json`` sidecar path next to ``poses.json``."""
    out = Path(output_path)
    return out.with_name(f"{out.stem}_adjustments.json")


__all__ = [
    "adjustments_sidecar_path",
    "match_graph_sidecar_path",
    "next_stitch_path",
    "normalize_extension",
    "poses_sidecar_path",
    "resolve_output_dir",
    "sanitize_stem",
    "validate_output_dir",
]

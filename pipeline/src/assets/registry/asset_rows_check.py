#!/usr/bin/env python3
"""Three-rows rule check for locked assets (P2-6 / #123, started in T83).

GPU-free. For every entry in the asset manifest(s) with `status: "locked"`:

1. the manifest row carries a `sha256` that matches the file on disk at
   `import_path` (falling back to `path`), and that `res://` path exists
   under `game/`;
2. a `pipeline/data/comfyui/provenance.jsonl` row whose `asset_id` equals the
   entry's `provenance_id` lists the imported path in `outputs`;
3. a `game/art/ai-register.csv` row whose `file` column is the imported path
   (for `kind` `clip`/`sprite_frames`: the `source.still` path, per
   `docs/planning/roadmap-proposals/manifest-v2.md` §3 — a clip's register row
   is its source still's row);
4. (T103) a locked clip row with `source.end_still` names the end still's
   provenance (`source.end_still_provenance`: kind + register row), and the
   end still has its own ai-register.csv row — an unregistered end still
   keeps the take out of the manifest.

Also checked for every entry: ids are unique and every `path`/`import_path`
is a `res://` path that exists. `placeholder` and `draft` entries are exempt
from the three-rows rule. Any disagreement is printed and exits 1.

Run from the repo root: `python3 pipeline/src/assets/registry/asset_rows_check.py`
"""

import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402

REPO_ROOT = _paths.REPO_ROOT
GAME_DIR = _paths.GAME_DIR
MANIFEST_PATH = _paths.MANIFEST_PATH
PROVENANCE_PATH = _paths.PROVENANCE_PATH
REGISTER_PATH = _paths.REGISTER_PATH

CLIP_KINDS = ("clip", "sprite_frames")

# A clip's tier is a link to its source still (owner decision 27): a clip row must
# not carry its own `tier`, and a locked clip's source-still register row must name
# a tier (T0/T1/T2) as a word before the clip can become a manifest row.
TIER_WORD = re.compile(r"\bT[012]\b")


def res_to_game(path: str) -> str | None:
    """`res://data/x` -> `data/x` (game/-relative); None when not a res:// path."""
    if not path.startswith("res://"):
        return None
    relative = path.removeprefix("res://")
    if Path(relative).is_absolute() or ".." in Path(relative).parts:
        return None
    return relative


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest_entries(manifest_paths: list[Path]) -> list[tuple[Path, dict[str, Any]]]:
    entries: list[tuple[Path, dict[str, Any]]] = []
    for manifest in manifest_paths:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        for entry in data.get("assets", []):
            entries.append((manifest, entry))
    return entries


def load_provenance(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def load_register(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def check_entries(
    entries: list[tuple[Path, dict[str, Any]]],
    game_root: Path,
    provenance: list[dict[str, Any]],
    register: list[dict[str, str]],
) -> list[str]:
    """All rule violations, as human-readable strings (empty list = pass)."""
    problems: list[str] = []
    seen_ids: set[str] = set()
    for manifest, entry in entries:
        where = f"{manifest.name}:{entry.get('id', '?')}"
        asset_id = str(entry.get("id", ""))
        if not asset_id:
            problems.append(f"{where}: missing id")
            continue
        if asset_id in seen_ids:
            problems.append(f"{where}: duplicate id")
        seen_ids.add(asset_id)

        import_path = str(entry.get("path") or "")
        if "import_path" in entry and entry["import_path"] != import_path:
            problems.append(f"{where}: import_path must match path {import_path!r}")
        game_rel = res_to_game(import_path)
        if game_rel is None:
            problems.append(f"{where}: import_path/path {import_path!r} is not a res:// path")
            continue
        target = game_root / game_rel
        if not target.is_file():
            problems.append(f"{where}: res:// path does not exist: {import_path}")
            continue

        if entry.get("kind") in CLIP_KINDS and "tier" in entry:
            problems.append(
                f"{where}: clip/sprite_frames must link its source still's tier, not store one"
            )
        if entry.get("status") != "locked":
            continue

        # Rule 1: sha256 on the manifest row matches the file on disk.
        expected = str(entry.get("sha256", ""))
        if not expected:
            problems.append(f"{where}: locked asset has no sha256")
        elif sha256_file(target) != expected:
            problems.append(f"{where}: sha256 mismatch for {import_path}")

        # Rule 2: provenance row with the entry's provenance_id lists the output.
        prov_id = str(entry.get("provenance_id", ""))
        rows = [r for r in provenance if str(r.get("asset_id")) == prov_id] if prov_id else []
        if not prov_id:
            problems.append(f"{where}: locked asset has no provenance_id")
        elif not rows:
            problems.append(f"{where}: no provenance.jsonl row with asset_id {prov_id!r}")
        elif len(rows) > 1:
            problems.append(f"{where}: duplicate provenance rows for {prov_id!r}")
        elif game_rel not in rows[0].get("outputs", []):
            problems.append(f"{where}: provenance rows for {prov_id!r} do not list {game_rel!r}")

        # Rule 3: ai-register.csv row (source still for clips/sprite_frames).
        if entry.get("kind") in CLIP_KINDS:
            register_file = str(entry.get("source", {}).get("still", ""))
        else:
            register_file = game_rel
        if not register_file:
            problems.append(f"{where}: clip/sprite_frames has no source.still")
        else:
            rows = [
                r
                for r in register
                if str(r.get("file", "")).removeprefix("game/")
                == register_file.removeprefix("game/")
            ]
            if not rows:
                problems.append(f"{where}: no ai-register.csv row with file {register_file!r}")
            elif len(rows) > 1:
                problems.append(f"{where}: duplicate register rows for {register_file!r}")
            elif entry.get("kind") in CLIP_KINDS and not any(
                TIER_WORD.search(" ".join(str(v) for v in r.values())) for r in rows
            ):
                # a take with owner verdict `keep` still cannot be a locked manifest
                # row unless the source still names a tier (owner decision 27)
                problems.append(
                    f"{where}: source still {register_file!r} register row names no tier (T0/T1/T2)"
                )
        # T103b: a take made with an end still must name the end still's provenance,
        # and a locked clip row cannot exist while the end still is unregistered.
        if entry.get("kind") in CLIP_KINDS:
            source = entry.get("source", {})
            end_still = str(source.get("end_still", "")) if isinstance(source, dict) else ""
            if end_still:
                prov = source.get("end_still_provenance") if isinstance(source, dict) else None
                if (
                    not isinstance(prov, dict)
                    or prov.get("kind") not in ("krita_paintover", "generated")
                    or not prov.get("register_file")
                ):
                    problems.append(
                        f"{where}: end still {end_still!r} has no source.end_still_provenance"
                        " (kind krita_paintover|generated + register_file)"
                    )
                elif str(prov["register_file"]).removeprefix("game/") != end_still.removeprefix(
                    "game/"
                ):
                    problems.append(
                        f"{where}: end still provenance names a different register file"
                    )
                reg_rows = [
                    r
                    for r in register
                    if str(r.get("file", "")).removeprefix("game/")
                    == end_still.removeprefix("game/")
                ]
                if len(reg_rows) > 1:
                    problems.append(f"{where}: duplicate register rows for end still {end_still!r}")
                if not reg_rows:
                    problems.append(
                        f"{where}: end still {end_still!r} is not registered in ai-register.csv;"
                        " a take made with it cannot be a manifest row"
                    )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--manifest",
        action="append",
        type=Path,
        default=None,
        help="manifest.json to check (repeatable; default: the central one)",
    )
    args = parser.parse_args(argv)
    manifests = args.manifest or [MANIFEST_PATH]
    entries = load_manifest_entries(manifests)
    problems = check_entries(
        entries,
        GAME_DIR,
        load_provenance(PROVENANCE_PATH),
        load_register(REGISTER_PATH),
    )
    if problems:
        for problem in problems:
            print(f"asset-rows: {problem}", file=sys.stderr)
        print(f"asset-rows: {len(problems)} problem(s)", file=sys.stderr)
        return 1
    print(f"asset-rows: ok ({len(entries)} manifest entries, locked rows all agree)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

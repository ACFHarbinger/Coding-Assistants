#!/usr/bin/env python3
"""Per-directory manifest aggregation for #123 (started in T90).

Per-directory `manifest.json` files under `game/` (except the central one) are
the source of truth (owner decision 27). This tool renders the central
`game/data/assets/manifest.json` the Godot loader reads: per-directory entries
override same-id central entries; central-only entries (today: the 43 v1
placeholder rows) are preserved unchanged — migrating them is out of scope.
Root fields of the existing central file are preserved (schema_version stays
until the P2-6 migration).

GPU-free. Run from the repo root:

    python3 pipeline/src/assets/registry/asset_manifest.py --check   # CI: exit 1 when stale
    python3 pipeline/src/assets/registry/asset_manifest.py --write   # regenerate the central file
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402

REPO_ROOT = _paths.REPO_ROOT
GAME_DIR = _paths.GAME_DIR
CENTRAL_PATH = _paths.MANIFEST_PATH


def per_directory_manifests(game_root: Path, central: Path) -> list[Path]:
    """Every manifest.json under game/ except the central file, sorted."""
    return sorted(p for p in game_root.rglob("manifest.json") if p.is_file() and p != central)


def collect_per_directory(game_root: Path, central: Path) -> dict[str, tuple[Path, dict[str, Any]]]:
    """asset id -> (source manifest, entry) from the per-directory manifests."""
    collected: dict[str, tuple[Path, dict[str, Any]]] = {}
    for manifest in per_directory_manifests(game_root, central):
        data = json.loads(manifest.read_text(encoding="utf-8"))
        for entry in data.get("assets", []):
            asset_id = str(entry.get("id", ""))
            if not asset_id:
                raise ValueError(f"{manifest}: missing asset id")
            if asset_id in collected:
                previous = collected[asset_id][0]
                raise ValueError(f"duplicate id {asset_id!r} in {previous} and {manifest}")
            collected[asset_id] = (manifest, entry)
    return collected


def render_central(
    central_path: Path, per_dir: dict[str, tuple[Path, dict[str, Any]]]
) -> dict[str, Any]:
    """The central manifest: existing root fields and entry order preserved;
    per-directory entries override same-id entries in place and new ids append sorted."""
    existing = json.loads(central_path.read_text(encoding="utf-8"))
    assets = list(existing.get("assets", []))
    existing_ids = {str(entry.get("id", "")) for entry in assets}
    for index, entry in enumerate(assets):
        asset_id = str(entry.get("id", ""))
        if asset_id in per_dir:
            assets[index] = per_dir[asset_id][1]
    assets.extend(per_dir[asset_id][1] for asset_id in sorted(set(per_dir) - existing_ids))
    out = {key: value for key, value in existing.items() if key != "assets"}
    out["assets"] = assets
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="exit 1 when the central file is stale")
    mode.add_argument("--write", action="store_true", help="regenerate the central file")
    args = parser.parse_args(argv)
    try:
        per_dir = collect_per_directory(GAME_DIR, CENTRAL_PATH)
    except ValueError as exc:
        print(f"asset-manifest: {exc}", file=sys.stderr)
        return 1
    rendered = render_central(CENTRAL_PATH, per_dir)
    current = json.loads(CENTRAL_PATH.read_text(encoding="utf-8"))
    if args.write:
        CENTRAL_PATH.write_text(json.dumps(rendered, indent=2) + "\n", encoding="utf-8")
        print(
            f"asset-manifest: wrote {CENTRAL_PATH} ({len(rendered['assets'])} entries, "
            f"{len(per_dir)} from per-directory manifests)"
        )
        return 0
    if args.check:
        if current == rendered:
            print(
                f"asset-manifest: ok ({len(rendered['assets'])} entries, "
                f"{len(per_dir)} per-directory)"
            )
            return 0
        print("asset-manifest: central manifest is stale; run --write", file=sys.stderr)
        return 1
    print(
        f"asset-manifest: {len(per_dir)} per-directory entries, "
        f"{len(rendered['assets'])} central entries total; use --check or --write"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

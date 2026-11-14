"""Compare two Eval v0 runs into a control-compatible Blind pack (§6.8)."""

from __future__ import annotations

import csv
import hashlib
import json
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rogue_play_pipeline.eval.grid import GROUND, assemble_side_by_side, decode_png
from rogue_play_pipeline.eval.run import EvalRunRecord, EvalSampleItem
from rogue_play_pipeline.eval.suite import EvalError

_PACK_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,48}$")
_PAIR_FILE_RE = re.compile(r"^pair_(\d{2,3})\.png$")
_MAPPING_FIELDNAMES = ("pair", "source", "variant", "seed", "cell")
BASELINE_MARK = "B0_v11"


class CompareError(EvalError, ValueError):
    """Two eval runs cannot be paired or packed into a valid Blind pack."""


@dataclass(frozen=True)
class BlindPackManifest:
    """Summary returned when two eval runs are exported to a Blind pack."""

    pack_name: str
    pack_dir: Path
    pair_count: int
    mapping_path: Path
    public_files: tuple[Path, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "pack_name": self.pack_name,
            "pack_dir": str(self.pack_dir),
            "pair_count": self.pair_count,
            "mapping_path": str(self.mapping_path),
            "public_files": [str(p) for p in self.public_files],
        }


def _seed_from_pack_name(pack_name: str) -> int:
    digest = hashlib.sha256(pack_name.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def build_blind_pack(
    baseline_run: EvalRunRecord,
    candidate_run: EvalRunRecord,
    *,
    pack_name: str,
    packs_root: Path | str,
    candidate_variant: str | None = None,
    shuffle_seed: int | None = None,
    require_exact_match: bool = True,
    cell_size: tuple[int, int] | None = None,
    gap: int = 8,
    background: tuple[int, int, int] = GROUND,
) -> BlindPackManifest:
    """Create a Blind A/B pack comparing ``baseline_run`` and ``candidate_run``.

    Matches the ``control/src/desk/blind.py`` on-disk contract:
    - ``<pack_dir>/public/pair_NN.png`` (composite side-by-side PNGs, no labels)
    - ``<pack_dir>/PRIVATE/mapping.csv`` with header
      ``pair,source,variant,seed,cell`` and ``B0_v11`` in the baseline basename.
    """
    if not isinstance(pack_name, str) or not _PACK_NAME_RE.fullmatch(pack_name):
        raise CompareError(f"pack_name {pack_name!r} must match {_PACK_NAME_RE.pattern}")
    if baseline_run.run_id == candidate_run.run_id:
        raise CompareError("baseline_run and candidate_run must be distinct runs")

    base_map: dict[tuple[str, int], EvalSampleItem] = {
        (item.prompt_id, item.seed): item for item in baseline_run.items
    }
    cand_map: dict[tuple[str, int], EvalSampleItem] = {
        (item.prompt_id, item.seed): item for item in candidate_run.items
    }

    if require_exact_match and set(base_map) != set(cand_map):
        missing_in_cand = sorted(set(base_map) - set(cand_map))
        missing_in_base = sorted(set(cand_map) - set(base_map))
        raise CompareError(
            "runs do not share the same (prompt_id, seed) set: "
            f"missing_in_candidate={missing_in_cand[:3]}, "
            f"missing_in_baseline={missing_in_base[:3]}"
        )

    common_keys = sorted(set(base_map) & set(cand_map))
    if not common_keys:
        raise CompareError("no matching (prompt_id, seed) samples between runs")

    root = Path(packs_root).resolve()
    pack_dir = (root / pack_name).resolve()
    if not pack_dir.is_relative_to(root) or pack_dir == root:
        raise CompareError(f"pack_dir escapes packs_root {root}")
    if pack_dir.exists() and any(pack_dir.iterdir()):
        raise CompareError(f"pack directory already exists and is non-empty: {pack_dir}")

    public_dir = pack_dir / "public"
    private_dir = pack_dir / "PRIVATE"
    public_dir.mkdir(parents=True, exist_ok=True)
    private_dir.mkdir(parents=True, exist_ok=True)

    rng = random.Random(_seed_from_pack_name(pack_name) if shuffle_seed is None else shuffle_seed)
    pad_width = 3 if len(common_keys) >= 100 else 2
    cand_label = (candidate_variant or candidate_run.checkpoint).strip()

    mapping_rows: list[dict[str, str]] = []
    public_files: list[Path] = []
    for pair_idx, (prompt_id, seed) in enumerate(common_keys, 1):
        base_item = base_map[(prompt_id, seed)]
        cand_item = cand_map[(prompt_id, seed)]
        baseline_on_left = rng.choice((True, False))

        left_item, right_item = (
            (base_item, cand_item) if baseline_on_left else (cand_item, base_item)
        )
        num_str = f"{pair_idx:0{pad_width}d}"
        pair_path = public_dir / f"pair_{num_str}.png"
        assemble_side_by_side(
            left_item.image_path,
            right_item.image_path,
            pair_path,
            cell_size=cell_size,
            gap=gap,
            background=background,
        )
        public_files.append(pair_path)

        base_name = base_item.image_path.name
        if BASELINE_MARK not in base_name:
            base_name = f"{BASELINE_MARK}_{base_name}"
        base_source = f"{baseline_run.run_id}/{base_name}"
        cand_source = f"{candidate_run.run_id}/{cand_item.image_path.name}"

        pair_label = f"Pair {num_str}"
        mapping_rows.append(
            {
                "pair": pair_label,
                "source": base_source,
                "variant": "baseline",
                "seed": str(seed),
                "cell": "L" if baseline_on_left else "R",
            }
        )
        mapping_rows.append(
            {
                "pair": pair_label,
                "source": cand_source,
                "variant": cand_label,
                "seed": str(seed),
                "cell": "R" if baseline_on_left else "L",
            }
        )

    mapping_path = private_dir / "mapping.csv"
    with mapping_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(_MAPPING_FIELDNAMES))
        writer.writeheader()
        writer.writerows(mapping_rows)

    (private_dir / "compare_manifest.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "pack_name": pack_name,
                "baseline_run_id": baseline_run.run_id,
                "baseline_checkpoint": baseline_run.checkpoint,
                "candidate_run_id": candidate_run.run_id,
                "candidate_checkpoint": candidate_run.checkpoint,
                "candidate_variant": cand_label,
                "suite_id": candidate_run.suite_id,
                "suite_version": candidate_run.suite_version,
                "pair_count": len(common_keys),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    return BlindPackManifest(
        pack_name=pack_name,
        pack_dir=pack_dir,
        pair_count=len(common_keys),
        mapping_path=mapping_path,
        public_files=tuple(public_files),
    )


def validate_blind_pack(pack_dir: Path | str) -> dict[str, Any]:
    """Verify ``pack_dir`` matches the ``control`` Blind pack format."""
    target = Path(pack_dir)
    if not _PACK_NAME_RE.fullmatch(target.name):
        raise CompareError(f"pack directory name {target.name!r} invalid for blind")

    public_dir = target / "public"
    mapping_path = target / "PRIVATE" / "mapping.csv"
    if not public_dir.is_dir():
        raise CompareError(f"{target}: missing public/ directory")
    if not mapping_path.is_file():
        raise CompareError(f"{target}: missing PRIVATE/mapping.csv")

    pair_numbers: list[str] = []
    for entry in sorted(public_dir.iterdir()):
        match = _PAIR_FILE_RE.fullmatch(entry.name)
        if not match or not entry.is_file():
            raise CompareError(f"{target}: unexpected public entry {entry.name!r}")
        decode_png(entry)
        pair_numbers.append(match.group(1))

    if not pair_numbers:
        raise CompareError(f"{target}: public/ has zero pair PNGs")

    with mapping_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != _MAPPING_FIELDNAMES:
            raise CompareError(
                f"{mapping_path}: header {reader.fieldnames} != {list(_MAPPING_FIELDNAMES)}"
            )
        by_pair: dict[str, dict[str, dict[str, str]]] = {}
        for row in reader:
            match = re.fullmatch(r"Pair (\d+)", row.get("pair", ""))
            if not match:
                raise CompareError(f"{mapping_path}: invalid pair label {row.get('pair')!r}")
            cell = row.get("cell", "")
            if cell not in ("L", "R"):
                raise CompareError(f"{mapping_path}: invalid cell {cell!r}")
            by_pair.setdefault(match.group(1), {})[cell] = row

    for num in pair_numbers:
        sides = by_pair.get(num, {})
        if set(sides) != {"L", "R"}:
            raise CompareError(f"{mapping_path}: pair {num} missing L or R mapping")
        has_baseline = any(BASELINE_MARK in Path(r["source"]).name for r in sides.values())
        if not has_baseline:
            raise CompareError(f"{mapping_path}: pair {num} missing {BASELINE_MARK} baseline source")

    return {"pack_name": target.name, "pairs": pair_numbers}

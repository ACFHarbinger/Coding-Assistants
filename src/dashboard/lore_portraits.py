"""Portrait mapping and serving for atlas characters (lane U1, #273).

Maps each character id to one curated identity still under
``game/art/concepts/``. The tier is recorded **only** from
``game/data/assets/manifest.json`` (matched by the asset's ``res://`` path);
it is never guessed, so an untracked still has ``tier: None`` and the lint
can report the gap. Rule 7 (safe-for-sharing) is enforced here,
server-side: with ``safe=1`` anything that is not provably T0 is replaced
by a generated mask, so no original image bytes can leak.

Control stays stdlib-only: both ``size=full`` and ``size=thumb`` serve the
locked original bytes today; the parameter exists so consumers can request
thumbs now and a later pre-scaling pass needs no client changes (Qt
downscales at decode time).
"""

from __future__ import annotations

import json
from pathlib import Path

from src.artlab.png_edit import encode_png
from src.dashboard.lore_index import LoreIndexError

MANIFEST_REL = "game/data/assets/manifest.json"
CONCEPTS_MANIFEST_REL = "game/art/concepts/manifest.json"

# Curated identity still per character id. Each entry is
# {"path": <repo-relative still>, "crop": [x, y, w, h] | None} with the crop
# in normalised coordinates for stills that show more than the character
# (stdlib-only control cannot crop JPEG/PNG at serve time, so a cropped
# entry is served from a pre-cropped derivative under
# $ROGUE_PLAY_DATA/atlas/portraits/<id>.<ext>; regenerate it with the
# documented command in docs/planning/lore-index-contract-v0.md, and the
# index still carries the rect for client-side cropping as a fallback).
# One line per re-point; art direction stays with Rogue Play Cross.
# Characters absent from this table (or the anonymous mysteries) have no
# portrait: the atlas renders its designed "?" state and the lore lint
# reports the gap.
PORTRAITS = {
    "charlotte": {"path": "game/art/concepts/character-1/neutral-locked.jpg"},
    "scarlett": {"path": "game/art/concepts/character-2/character_2-draft.jpg"},
    "sabine": {"path": "game/art/concepts/character-3/character_3-concept.jpg"},
    "seraphine": {"path": "game/art/concepts/character-4/character_4-concept.jpg"},
    "aurora": {"path": "game/art/concepts/character-5/thigh-slimmed/armour.jpg"},
    "tsubaki": {"path": "game/art/concepts/character-6/final.jpg"},
    "melisande": {"path": "game/art/concepts/character-7/combat.jpg"},
    "yuzuki": {"path": "game/art/concepts/character-8/final.jpg"},
    "thalassa": {"path": "game/art/concepts/boss-1/thalassa-combat.jpg"},
    "aster": {"path": "game/art/concepts/boss-2/boss_2-draft.jpg"},
    "vaelen": {"path": "game/art/concepts/boss-3/vaelen-combat.jpg"},
    "nyxara": {"path": "game/art/concepts/boss-3/nyxara-combat.jpg"},
    "circlet_guard": {"path": "game/art/concepts/boss-2/circlet-guard/circlet-guard-combat.png"},
    "rose": {"path": "game/art/concepts/elite-1/prelate/prelate-combat.jpg"},
    "verity": {"path": "game/art/concepts/elite-2/nightshade-draft.jpg"},
    "michiko": {"path": "game/art/concepts/elite-3/necromancer/necromancer-combat.jpg"},
    "izumi": {"path": "game/art/concepts/elite-3/necromancer/izumi-combat.jpg"},
    "tsuki": {"path": "game/art/concepts/elite-3/necromancer/necromancer-combat.jpg",
              "crop": [0.10, 0.58, 0.24, 0.35]},
    "cord_bound_bailiff": {"path": "game/art/concepts/mob-1/cord_bound_bailiff-draft.jpg"},
    "bailiff": {"path": "game/art/concepts/mob-1/cord_bound_bailiff-draft.jpg"},
}

# Deliberate gaps, kept in code so the lint can quote intent:
# client / childhood_friend — anonymous by design (intentional mysteries),
# no portrait will ever be "found" for them.

_MASK_SIZE = 96


def mask_png() -> bytes:
    """Deterministic masked placeholder: diagonal hatch on velvet plum."""
    base = (42, 36, 51)
    hatch = (34, 29, 43)
    rows = []
    for y in range(_MASK_SIZE):
        row = bytearray()
        for x in range(_MASK_SIZE):
            row.extend(hatch if (x + y) % 16 < 8 else base)
        rows.append(row)
    return encode_png(_MASK_SIZE, _MASK_SIZE, 3, rows)


def _manifest_rows(repo: Path) -> dict[str, dict]:
    """Both manifests keyed by ``res://`` path: the game asset manifest and
    the concept-still manifest (the tier source of record for portraits).

    The same path may be registered in both (the repo tracks portrait stills
    in both manifests); duplicate rows must agree on the tier, and the
    concept-manifest row wins. A tier disagreement is a registration
    conflict and fails loudly.
    """
    rows: dict[str, dict] = {}
    for rel in (MANIFEST_REL, CONCEPTS_MANIFEST_REL):
        path = repo / rel
        if not path.is_file():
            raise LoreIndexError(f"{rel}: file not found")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise LoreIndexError(f"{rel}: invalid JSON: {exc}") from exc
        assets = data.get("assets")
        if not isinstance(assets, list):
            raise LoreIndexError(f"{rel}: assets list missing")
        for row in assets:
            if not isinstance(row, dict) or not row.get("path"):
                continue
            previous = rows.get(row["path"])
            if previous is not None and previous.get("tier") != row.get("tier"):
                raise LoreIndexError(
                    f"{row['path']}: tier conflict between manifests "
                    f"({previous.get('tier')!r} vs {row.get('tier')!r})")
            rows[row["path"]] = row
    return rows


def _res_path(rel: str) -> str:
    return "res://" + rel.split("/", 1)[1] if rel.startswith("game/") else rel


def _validate_crop(cid: str, crop: object) -> list[float] | None:
    if crop is None:
        return None
    if (not isinstance(crop, (list, tuple)) or len(crop) != 4
            or any(not isinstance(v, (int, float)) or isinstance(v, bool) for v in crop)):
        raise LoreIndexError(f"portrait for {cid!r}: crop must be [x, y, w, h] numbers")
    x, y, w, h = (float(v) for v in crop)
    if not all(0.0 <= v <= 1.0 for v in (x, y)) or not (0.0 < w <= 1.0 and 0.0 < h <= 1.0):
        raise LoreIndexError(f"portrait for {cid!r}: crop values out of range: {crop!r}")
    if x + w > 1.0 or y + h > 1.0:
        raise LoreIndexError(f"portrait for {cid!r}: crop rect exceeds the image: {crop!r}")
    return [x, y, w, h]


def portrait_map(repo: Path, character_ids: list[str]) -> dict[str, dict]:
    """Resolve every given character id to its portrait record.

    ``available`` is False for unmapped ids. A mapped file that no longer
    exists is mapping rot and fails loudly — re-point ``PORTRAITS`` instead.
    """
    repo = Path(repo)
    rows = _manifest_rows(repo)
    out: dict[str, dict] = {}
    for cid in character_ids:
        entry = PORTRAITS.get(cid)
        if entry is None:
            out[cid] = {"available": False, "tier": None, "path": None, "crop": None,
                        "url_thumb": None, "url_full": None, "source": None}
            continue
        rel = entry["path"]
        crop = _validate_crop(cid, entry.get("crop"))
        if not (repo / rel).is_file():
            raise LoreIndexError(f"portrait for {cid!r} not found: {rel} "
                                 "(re-point PORTRAITS)")
        row = rows.get(_res_path(rel))
        out[cid] = {
            "available": True,
            "tier": row.get("tier") if row else None,
            "path": rel,
            "crop": crop,
            "url_thumb": f"/lore/portrait/{cid}?size=thumb&safe=0",
            "url_full": f"/lore/portrait/{cid}?size=full&safe=0",
            "source": {"file": rel, "manifest": row.get("id") if row else None},
        }
    return out


def derivative_path(character_id: str, source_rel: str) -> Path:
    """Pre-cropped derivative for a crop entry: $ROGUE_PLAY_DATA/atlas/portraits/."""
    from src.artlab.jobs import data_root
    ext = ".png" if source_rel.endswith(".png") else ".jpg"
    return data_root() / "atlas" / "portraits" / f"{character_id}{ext}"


def serve_portrait(repo: Path, character_id: str, *, size: str, safe: bool) -> tuple[bytes, str]:
    """Bytes + content type for the portrait route (rule 7 enforced here).

    ``size`` is ``full`` or ``thumb`` (same original bytes today, see module
    docstring). ``safe=True`` masks everything that is not provably T0.
    A crop entry serves the pre-cropped derivative when it exists, else the
    original still (the index carries the rect for client-side cropping).
    Raises LoreIndexError on mapping rot.
    """
    if size not in ("full", "thumb"):
        raise LoreIndexError(f"size must be full or thumb, got {size!r}")
    record = portrait_map(repo, [character_id]).get(character_id)
    if not record or not record["available"]:
        raise KeyError(character_id)
    if safe and record["tier"] != "T0":
        return mask_png(), "image/png"
    rel = record["path"]
    if record["crop"] is not None:
        derivative = derivative_path(character_id, rel)
        if derivative.is_file():
            data = derivative.read_bytes()
            return data, "image/png" if rel.endswith(".png") else "image/jpeg"
    data = (Path(repo) / rel).read_bytes()
    if rel.endswith(".png"):
        return data, "image/png"
    return data, "image/jpeg"

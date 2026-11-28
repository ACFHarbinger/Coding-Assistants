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

# Curated identity still per character id. One line per re-point; art
# direction stays with Rogue Play Cross. Characters absent from this table
# (or the anonymous mysteries) have no portrait: the atlas renders its
# designed "?" state and the lore lint reports the gap.
PORTRAITS = {
    "charlotte": "game/art/concepts/character-1/neutral-locked.jpg",
    "scarlett": "game/art/concepts/character-2/character_2-draft.jpg",
    "sabine": "game/art/concepts/character-3/character_3-concept.jpg",
    "seraphine": "game/art/concepts/character-4/character_4-concept.jpg",
    "aurora": "game/art/concepts/character-5/thigh-slimmed/armour.jpg",
    "tsubaki": "game/art/concepts/character-6/final.jpg",
    "melisande": "game/art/concepts/character-7/combat.jpg",
    "yuzuki": "game/art/concepts/character-8/final.jpg",
    "aster": "game/art/concepts/boss-2/boss_2-draft.jpg",
    "vaelen": "game/art/concepts/boss-3/vaelen-combat.jpg",
    "nyxara": "game/art/concepts/boss-3/nyxara-combat.jpg",
    "circlet_guard": "game/art/concepts/boss-2/circlet-guard/circlet-guard-combat.png",
    "rose": "game/art/concepts/elite-1/prelate/prelate-combat.jpg",
    "verity": "game/art/concepts/elite-2/nightshade-draft.jpg",
    "michiko": "game/art/concepts/elite-3/necromancer/necromancer-combat.jpg",
    "izumi": "game/art/concepts/elite-3/necromancer/izumi-combat.jpg",
    "cord_bound_bailiff": "game/art/concepts/mob-1/cord_bound_bailiff-draft.jpg",
    "bailiff": "game/art/concepts/mob-1/cord_bound_bailiff-draft.jpg",
}

# Deliberate gaps, kept in code so the lint can quote intent:
# thalassa — boss-1/ holds only allure and story stills, no identity still.
# tsuki — no hound still exists. client / childhood_friend — anonymous by
# design (intentional mysteries), no portrait will ever be "found" for them.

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
    path = repo / MANIFEST_REL
    if not path.is_file():
        raise LoreIndexError(f"{MANIFEST_REL}: file not found")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise LoreIndexError(f"{MANIFEST_REL}: invalid JSON: {exc}") from exc
    rows = data.get("assets")
    if not isinstance(rows, list):
        raise LoreIndexError(f"{MANIFEST_REL}: assets list missing")
    return {row.get("path"): row for row in rows if isinstance(row, dict) and row.get("path")}


def _res_path(rel: str) -> str:
    return "res://" + rel.split("/", 1)[1] if rel.startswith("game/") else rel


def portrait_map(repo: Path, character_ids: list[str]) -> dict[str, dict]:
    """Resolve every given character id to its portrait record.

    ``available`` is False for unmapped ids. A mapped file that no longer
    exists is mapping rot and fails loudly — re-point ``PORTRAITS`` instead.
    """
    repo = Path(repo)
    rows = _manifest_rows(repo)
    out: dict[str, dict] = {}
    for cid in character_ids:
        rel = PORTRAITS.get(cid)
        if rel is None:
            out[cid] = {"available": False, "tier": None, "path": None,
                        "url_thumb": None, "url_full": None, "source": None}
            continue
        if not (repo / rel).is_file():
            raise LoreIndexError(f"portrait for {cid!r} not found: {rel} "
                                 "(re-point PORTRAITS)")
        row = rows.get(_res_path(rel))
        out[cid] = {
            "available": True,
            "tier": row.get("tier") if row else None,
            "path": rel,
            "url_thumb": f"/lore/portrait/{cid}?size=thumb&safe=0",
            "url_full": f"/lore/portrait/{cid}?size=full&safe=0",
            "source": {"file": rel, "manifest": row.get("id") if row else None},
        }
    return out


def serve_portrait(repo: Path, character_id: str, *, size: str, safe: bool) -> tuple[bytes, str]:
    """Bytes + content type for the portrait route (rule 7 enforced here).

    ``size`` is ``full`` or ``thumb`` (same original bytes today, see module
    docstring). ``safe=True`` masks everything that is not provably T0.
    Raises LoreIndexError on mapping rot.
    """
    if size not in ("full", "thumb"):
        raise LoreIndexError(f"size must be full or thumb, got {size!r}")
    record = portrait_map(repo, [character_id]).get(character_id)
    if not record or not record["available"]:
        raise KeyError(character_id)
    if safe and record["tier"] != "T0":
        return mask_png(), "image/png"
    data = (Path(repo) / record["path"]).read_bytes()
    if record["path"].endswith(".png"):
        return data, "image/png"
    return data, "image/jpeg"

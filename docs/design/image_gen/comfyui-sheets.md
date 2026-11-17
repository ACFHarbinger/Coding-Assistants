# ComfyUI character sheets — how to add a character, an expression, a pose

**Date:** 2026-11-17
**Author:** mistral (Task T8 — preset schema and a how-to)
**Workflow:** `game/tools/art/comfyui/workflows/character_lock.v1.json`
**Runner:** `game/tools/art/comfyui/character_sheet.py`
**Schemas:** `game/tools/art/comfyui/characters/_schema.json` (`rp-character-sheet@1`), `characters/_presets.schema.json` (`rp-character-presets@1`), enforced by `game/tests/tools/test_character_sheet_schema.py`

Every command below was run on 2026-11-17 against the local ComfyUI (`http://127.0.0.1:8188`, ComfyUI 0.43.2) from `game/`:

```
cd game
uv run python tools/art/comfyui/character_sheet.py <sheet> [flags]
```

Renders are drafts: they land in `temp/renders/character_sheet/<id>/` (gitignored) and no provenance row is written.

---

## 1. What a sheet is

`characters/<id>.json` is a `rp-character-sheet@1` document: the `lock` concept image (path under `game/`), one `tags` string per prompt slot, optional `settings` overrides, an optional `skeleton` fit, and optional per-character `poses` / `expressions` patches. Shared defaults live in `characters/_presets.json` (`rp-character-presets@1`): `tag_order` (slot order in the prompt), `face_slots` (what the face pass reads), default `settings`, and the shared `expressions` and standing `poses`.

Both files are validated: `python3 -m unittest discover -s game/tests/tools -p "test_character_sheet_schema.py"` (also part of `just comfy-check` and the `comfyui-sheets` CI job). The test checks the schemas plus the cross-file rules: tag slots come from `tag_order`, `settings` keys are known `run_batch` prompt parameters, every pose `skeleton` is a real `pose_maps.POSES` name with an ordered `area` box `[x0, y0, x1, y1]` (`x0 < x1`, `y0 < y1`), skeleton fits are positive `scale` + two-number `offset`, and `--init` output passes the sheet schema.

Quick offline inspection:

```
uv run python tools/art/comfyui/character_sheet.py character-1 --list
# expressions: defeated, determined, eyes_closed, flustered, smile, teasing
# poses: hand_on_cap, hand_on_hip, left_hand_on_hip, open_palm, salute

uv run python tools/art/comfyui/character_sheet.py character-1 --dry-run --expression smile
# prints the compiled run_batch prompt JSON; no server contact
```

## 2. Add a character

```
uv run python tools/art/comfyui/character_sheet.py character-4 --init art/concepts/character-4/neutral-locked.jpg
```

`--init` writes `characters/character-4.json` with the lock path and one empty tag per `tag_order` slot (except `style`). Then:

1. **Fill the tags by hand, from the lock image only.** There is no tagger on the server; a tag for something not in the image redraws the face or outfit. Put eye colour in `eyes` (so `eyes_closed` can drop it), headwear and earrings in `head`, and so on per the `notes` in the new sheet.
2. **Fit the skeleton** (standing figures only — `--fit-auto` assumes a standing figure):
   ```
   uv run python tools/art/comfyui/character_sheet.py character-4 --fit-auto
   # "skeleton": {"scale": 0.94, "offset": [53, -37]}   (example from a probe of character-1's lock)
   # .../temp/renders/character_sheet/character-4/_fit_auto.png  (check the skeleton sits on the figure, then --write)
   uv run python tools/art/comfyui/character_sheet.py character-4 --fit-auto --write
   ```
   Look at `_fit_auto.png`: write the fit only if the skeleton sits on the figure; otherwise record the failure. `--fit-preview` redraws the skeleton over the lock (`_fit_preview.png`), and `--fit-preview --pose salute` draws a specific pose skeleton — both need a `skeleton` in the sheet, so on a fresh `--init` sheet run `--fit-auto` first (`--fit-preview` on a sheet without a skeleton fails with `KeyError: 'skeleton'` — reported to claude on the bus).
3. **Check the sheet compiles against the running server, without rendering:**
   ```
   uv run python tools/art/comfyui/character_sheet.py character-4 --validate --expression smile
   # ok  character-4_smile_seed2026111142  (47 nodes)
   ```
4. **Render and report:**
   ```
   uv run python tools/art/comfyui/character_sheet.py character-4 --expression all --report --max-drift 6 --contact
   ```
   One render verified end to end on character-1: `character-1 --expression smile --report --max-drift 6` → `drift 1.5  ok`, overall `PASS`.

## 3. Add an expression

Edit `characters/_presets.json` → `expressions`. An expression is a patch in the same slot shape as the existing ones: face tags only in `tags` (slot names from `tag_order`), `stages: {"free_face": true}`, and `face_denoise: 0.6`. Example shape:

```json
"flustered": {
  "tags": { "expression": "embarrassed, blush, parted_lips, furrowed_brow" },
  "stages": { "free_face": true },
  "face_denoise": 0.6
}
```

A sheet may override or add expressions under its own `"expressions"` key. Then test on every character that uses it:

```
uv run python tools/art/comfyui/character_sheet.py character-1 --expression flustered --report --max-drift 6
```

## 4. Add a pose

1. Add a skeleton to `POSES` in `game/tools/art/comfyui/pose_maps.py` — 18 keypoints in COCO-18 order, coordinates in the 832x1344 pose-map space (see `BASE` and the standing entries; seated/lying characters get their own base, e.g. `C2_BASE`/`C3_BASE`).
2. Add a `poses` entry — in `_presets.json` for shared standing poses, or in the character's own sheet for character-specific ones (as `character-2`/`character-3` do):
   ```json
   "left_hand_on_hip": {
     "tags": { "pose": "standing, hand_on_own_hip" },
     "skeleton": "lhip",
     "area": [469, 268, 677, 760]
   }
   ```
   `area` is the single box the repose pass repaints, in pose-map coordinates; it is moved onto the character by the sheet's `skeleton` scale/offset. Keep the box tight — a box that spans a prop erases and redraws it (see the T6 findings on the bus).
3. Check and render (a pose needs a `skeleton` fit in the sheet, otherwise the runner refuses with "needs a skeleton fit in the sheet"):
   ```
   uv run python tools/art/comfyui/character_sheet.py character-1 --fit-preview --pose salute
   uv run python tools/art/comfyui/character_sheet.py character-1 --pose salute --report --max-drift 6
   ```

## 5. Reading `--report`

`--report` prints one line per render — name, colour drift from the lock, verdict — and a final `PASS`/`FAIL` (exit code 1 on FAIL). `--max-drift N` adds a drift failure and implies `--report`.

| Verdict | Meaning |
| --- | --- |
| `ok` | no smear, no recolour, drift within `--max-drift` |
| `SMEARED` | a solid 2x2 block of soft cells inside the detected face region — a lost patch. The runner retries up to `--retries` (default 2) with a bumped seed; the last render is kept with a warning if it stays smeared |
| `RECOLOURED` | a solid 2x2 block of cells more than 15 CIELAB units from the lock (a prop changed colour), ignoring the area a pose repaints |
| `drift over N` | mean colour drift from the lock above `--max-drift` |

Drift is a relative metric (the L channel is scaled to 0–100, a/b stay 0–255), so use it as a threshold, not an absolute. `--contact` additionally writes `_contact.png` with drift labels. A report PASS is necessary, not sufficient: also look at the render — a pose that moves the hand but loses a prop or recolours it is a visual FAIL even when the report passes (T6's seated-pose results are the example).

## 6. Do not game the checks

Do not change `_presets.json`, the workflow JSON, or the runner to make a report pass; record what the workflow got wrong and post it on the agent bus. The schemas and `test_character_sheet_schema.py` are the contract: `just comfy-check` (ruff, format, mypy, pyright, character tests, `run_batch.py --dry-run`) must stay green, and any new sheet or doc must pass `cd pipeline && uv run --no-project --with pytest --with pyyaml pytest tests/test_banned_tags.py`.

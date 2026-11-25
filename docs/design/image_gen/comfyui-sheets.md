# ComfyUI character sheets — how to add a character, an expression, a pose

**Date:** 2026-11-17
**Author:** mistral (Task T8 — preset schema and a how-to; updated for sprint 3, T13, and sprint 4, T19)
**Workflow:** `pipeline/data/comfyui/workflows/character_lock.v1.json`
**Runner:** `pipeline/src/assets/images/character_sheet.py`
**Schemas:** `pipeline/data/comfyui/characters/_schema.json` (`rp-character-sheet@1`), `characters/_presets.schema.json` (`rp-character-presets@1`), enforced by `pipeline/test/assets/test_character_sheet_schema.py`

Every command below was originally verified on 2026-11-17 against the local ComfyUI (`http://127.0.0.1:8188`, ComfyUI 0.43.2) and now runs from the repository root:

```
uv run python pipeline/src/assets/images/character_sheet.py <sheet> [flags]
```

Renders are drafts: they land in `temp/renders/character_sheet/<id>/` (gitignored) and no provenance row is written.

---

## 1. What a sheet is

`characters/<id>.json` is a `rp-character-sheet@1` document: the `lock` concept image (path under `game/`), one `tags` string per prompt slot, optional `settings` overrides, an optional `skeleton` fit, and optional per-character `poses` / `expressions` patches. Shared defaults live in `characters/_presets.json` (`rp-character-presets@1`): `tag_order` (slot order in the prompt), `face_slots` (what the face pass reads), default `settings`, and the shared `expressions` and standing `poses`.

Every key `_schema.json` allows (required keys in bold) — this table is the contract both ways: a key documented here exists in the schema, and a schema key missing here is a doc bug:

| key | meaning |
| --- | --- |
| **`format`** | always `"rp-character-sheet@1"` |
| **`id`** | sheet id; must equal the file name (`character-4.json` → `"character-4"`) |
| **`lock`** | concept image path under `game/`; must exist (schema test) |
| **`tags`** | one string per `tag_order` slot (except `style`) |
| `notes` | free text; the evidence for `skip_*` / box / `recolour_ignore` decisions goes here |
| `settings` | `run_batch` prompt-parameter overrides, merged over the presets — including `seed`, the default seed when no `--seed` flag is given (`ember-retort-still` sets `7`: the shared default 2026111142 paints its dial grey, T54) |
| `skeleton` | the `--fit-auto` fit: positive `scale` + two-number `offset` |
| `poses` / `expressions` | per-character patches that merge over the shared ones |
| `skip_poses` / `skip_expressions` | shared names to drop (`"*"` = all) |
| `skip_seeds` | `{expression: [seeds]}` that never give a usable render |
| `recolour_ignore` | picture-fraction boxes the colour checks leave out (background light sources only — §8) |

Both files are validated: `python3 -m unittest discover -s pipeline/test/assets -p "test_character_sheet_schema.py"` (also part of `just comfy-check` and the `comfyui-sheets` CI job). The test checks the schemas plus the cross-file rules: tag slots come from `tag_order`, `settings` keys are known `run_batch` prompt parameters (including `repose_positive`), every pose `skeleton` is a real `pose_maps.POSES` name with ordered `area` / `more_areas` boxes (`x0 < x1`, `y0 < y1`), skeleton fits are positive `scale` + two-number `offset`, a sheet `expressions` entry names a `_presets.json` expression or defines its own `tags`, top-level `recolour_ignore` boxes are ordered picture fractions, and `--init` output passes the sheet schema.

Sheet entries **merge** over the shared presets (`merge_patches`): a sheet's `expressions`/`poses` entry of the same name changes only what it names and keeps the rest of the shared entry. Character 3's crop-tip fix is the example — its sheet sets `"defeated": {"stages": {"free_face": false}, "face_denoise": 0.35}` and keeps the preset's face tags.

Quick offline inspection:

```
uv run python pipeline/src/assets/images/character_sheet.py character-1 --list
# expressions: defeated, determined, eyes_closed, flustered, smile, teasing
# poses: hand_on_cap, hand_on_hip, left_hand_on_hip, open_palm, salute

uv run python pipeline/src/assets/images/character_sheet.py character-1 --dry-run --expression smile
# prints the compiled run_batch prompt JSON; no server contact
```

## 2. Add a character

```
uv run python pipeline/src/assets/images/character_sheet.py character-4 --init art/concepts/character-4/neutral-locked.jpg
```

`--init` writes `characters/character-4.json` with the lock path and one empty tag per `tag_order` slot (except `style`). Then:

1. **Fill the tags by hand, from the lock image only.** There is no tagger on the server; a tag for something not in the image redraws the face or outfit. Put eye colour in `eyes` (so `eyes_closed` can drop it), headwear and earrings in `head`, and so on per the `notes` in the new sheet. For a **multi-figure lock** (twin sovereigns, the necromancer's second figure), set `settings.face_keep_box` to the `[x0, y0, x1, y1]` box — in ship pixels — of the figure the face pass may touch (default: the whole image); `settings.lock_box` (or `lock_box2`) does the same for the `lock_paste` stage, and a `lock_box`/`lock_box2` requires `stages.lock_paste: true` and vice versa (schema-test-enforced). All box settings are schema-validated: four integers, `x0 < x1`, `y0 < y1`, within the sheet's `ship_width`/`ship_height` (merged over `_presets.json`). Example: twin-sovereigns sets `"face_keep_box": [720, 120, 980, 420]`. Mention the extra figures in the sheet's `notes` — `sheet_status.py` surfaces that as a `multi-figure` hint.

   **When the owner locks a new look** (a `*-concept.jpg` next to the old `*-draft.jpg`), do not just retag: re-point `lock` at the new image, re-run `--fit-auto` (`--seated` for seated/lying) and re-check `_fit_auto.png`, and rewrite the tags from the new image. Skin-colour tags are the owner's stated exception and are mutually exclusive per sheet: `tan` and `pale_skin` must never appear together in one sheet (schema-test-enforced). `sheet_status.py` marks a sheet whose `-draft` lock has a `-concept` sibling as `superseded` (currently `character-3-v37j`).

   **When the owner changes only the skin tone**, derive a lock with `skin_lock.py` instead of retagging against the old one: `uv run --with numpy --with pillow python skin_lock.py SRC DST --target R,G,B --shading 0.9` (e.g. `character_3-concept-peach.jpg` came from `character_3-concept.jpg` at `--target 224,166,151 --shading 0.9`), then re-point the sheet's `lock` at the derived file. Do not fight the lock with tags: the T42 study showed no sheet setting makes the skin paler or tanner than the lock — the lock decides the tone, the sheet only names it (`pale_skin`, never with `tan`; the owner wants her white/fair, not too pale, so do not push a derived lock paler than the approved one). `sheet_status.py` recognises a derived lock by name (`X-concept-<tone>.<ext>` next to `X-concept.<ext>`), lists it as the sheet's lock with a `derived from` note, and does not list its source as an unsheeted candidate.
2. **Fit the skeleton** (standing figures only — `--fit-auto` assumes a standing figure):
   ```
   uv run python pipeline/src/assets/images/character_sheet.py character-4 --fit-auto
   # "skeleton": {"scale": 0.94, "offset": [53, -37]}   (example from a probe of character-1's lock)
   # .../temp/renders/character_sheet/character-4/_fit_auto.png  (check the skeleton sits on the figure, then --write)
   uv run python pipeline/src/assets/images/character_sheet.py character-4 --fit-auto --write
   ```
   Look at `_fit_auto.png`: write the fit only if the skeleton sits on the figure; otherwise record the failure. `--fit-preview` redraws the skeleton over the lock (`_fit_preview.png`), and `--fit-preview --pose salute` draws a specific pose skeleton — both need a `skeleton` in the sheet, so on a fresh `--init` sheet run `--fit-auto` first (`--fit-preview` without one exits 1 with `no skeleton fit in the sheet; run --fit-auto first`; verified on a probe sheet). For **seated or lying** figures, `--fit-auto --seated` sizes the skeleton from the face width alone (`scale = 0.94 * face_w / 139`) — on Character 2 it returns `{"scale": 1.325, "offset": [-139, -100]}`, within 3% of the hand-fitted `1.3`; a starting point, not a replacement for looking at `_fit_auto.png`.
3. **Check the sheet compiles against the running server, without rendering:**
   ```
   uv run python pipeline/src/assets/images/character_sheet.py character-4 --validate --expression smile
   # ok  character-4_smile_seed2026111142  (47 nodes)
   ```
4. **Render and report:**
   ```
   uv run python pipeline/src/assets/images/character_sheet.py character-4 --expression all --report --max-drift 6 --contact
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

A sheet may also carry its own `"expressions"` entries: same-name entries merge over the shared ones (change only what they name — see Character 3 above), and a name that is **not** in `_presets.json` must define its own `tags`; the schema test enforces this. A **faceless** character instead sets `"skip_expressions": ["*"]` (or lists individual `_presets.json` expression names — same rule as `skip_poses`, schema-test-enforced): `--expression all` then renders the plain lock once. `sheet_status.py` shows this in the `notes` column. When an expression only works on some seeds, set `"skip_seeds": {"eyes_closed": [7, 101]}` (names must be `_presets.json` or sheet expressions, seeds integers — schema-test-enforced); `--seed` runs skip them with a message, and the roster counts a `skip` cell as ok, not as a failure. Then test on every character that uses it:

```
uv run python pipeline/src/assets/images/character_sheet.py character-1 --expression flustered --report --max-drift 6
```

## 4. Add a pose

1. Add a skeleton to `POSES` in `pipeline/src/assets/images/pose_maps.py` — 18 keypoints in COCO-18 order, coordinates in the 832x1344 pose-map space (see `BASE` and the standing entries; seated/lying characters get their own base, e.g. `C2_BASE`/`C3_BASE`).
2. Add a `poses` entry — in `_presets.json` for shared standing poses, or in the character's own sheet for character-specific ones (as `character-2`/`character-3` do):
   ```json
   "left_hand_on_hip": {
     "tags": { "pose": "standing, hand_on_own_hip" },
     "skeleton": "lhip",
     "area": [469, 268, 677, 760]
   }
   ```
   `area` is the box the repose pass repaints, in pose-map coordinates; it is moved onto the character by the sheet's `skeleton` scale/offset. Keep the box tight — a box that spans a prop erases and redraws it (see the T6 findings on the bus). Two more keys:
   - `more_areas` (optional list of further `[x0, y0, x1, y1]` boxes, repainted together with `area`) — use it to move a limb without covering what must stay. Character 3's `left_hand_to_face` repaints `area: [606, 290, 698, 602]` plus `more_areas: [[465, 203, 689, 321]]` over the face, leaving the breast, harness, pouch and vials outside.
   - `repose_positive` (optional string): the text the repaint pass sees *instead of* the full prompt. Use it to keep tags for things elsewhere in the picture out of the repainted box — Character 2's `left_hand_on_thigh` sets it with `bare_hands` and no `red_gloves`, so the bare left hand is not painted as a red glove while the candle hand keeps its glove.
3. **Skip the shared poses a character cannot do** with `"skip_poses"` in the sheet: `"*"` drops all shared standing poses, or list individual `_presets.json` pose names (seated figure, hands full). The sheet's own `poses` are kept. Character 2, Character 3 and elite-2 set `["*"]` — `character_sheet.py elite-2 --list` then shows `poses: (none)` (verified). Names must be `"*"` or a real preset pose; the schema test enforces it.

   Both keys are schema-validated; a malformed or inverted box fails `test_character_sheet_schema.py`. Verify a pose compiles without rendering (verified on `character-3-v37j`, where the bed poses live since T41: stages `{repose: true}`, `repose_positive` set):
   ```
   uv run python pipeline/src/assets/images/character_sheet.py character-3-v37j --pose left_hand_to_face --dry-run
   ```
4. Check and render (a pose needs a `skeleton` fit in the sheet, otherwise the runner refuses with "needs a skeleton fit in the sheet"):
   ```
   uv run python pipeline/src/assets/images/character_sheet.py character-1 --fit-preview --pose salute
   uv run python pipeline/src/assets/images/character_sheet.py character-1 --pose salute --report --max-drift 6
   ```

## 5. Reading `--report`

`--report` prints one line per render — name, colour drift from the lock, verdict — and a final `PASS`/`FAIL` (exit code 1 on FAIL). `--max-drift N` adds a drift failure and implies `--report`.

| Verdict | Meaning |
| --- | --- |
| `ok` | no smear, no recolour, no desaturation, drift within `--max-drift` |
| `SMEARED` | a solid 2x2 block of soft cells inside the detected face region — a lost patch |
| `RECOLOURED` | a solid 2x2 block of cells more than 15 CIELAB units from the lock (a prop changed colour), ignoring the area a pose repaints |
| `DESATURATED` | on a 54x72 grid, a solid 2x2 block of cells whose chroma in the lock is at least 30 but the render keeps under 60% of — a vivid prop gone muted at the same hue |
| `drift over N` | mean colour drift from the lock above `--max-drift` |

Any of `SMEARED`, `RECOLOURED` or `DESATURATED` makes the runner retry with the next seed (up to `--retries`, default 2); the last render is kept with a warning if it still fails.

Drift is a relative metric (the L channel is scaled to 0–100, a/b stay 0–255), so use it as a threshold, not an absolute. `--contact` additionally writes `_contact.png` with drift labels. `--report-json FILE` also writes the verdicts as JSON for scripts — one object per render with keys `render`, `path`, `drift`, `smeared`, `recoloured`, `desaturated`, `over_drift`, `ok`, `retries` (verified: `character-1 --expression smile --report --max-drift 6 --report-json out.json` → drift `1.48`, all checks false, `"ok": true`).

A report PASS is necessary, not sufficient: also look at the render — a pose that moves the hand but loses a prop or recolours it is a visual FAIL even when the report passes (T6's seated-pose results are the example).

**What `RECOLOURED` and `DESATURATED` can and cannot see** (calibrated in `comfy-recolour-calibration.md`): `RECOLOURED` fires when a solid 2x2 block of cells on the 27x36 grid is more than 15 CIELAB units from the lock, ignoring pose-repaint areas. That catches large patches (elite-2's flask changing colour) but misses small or sparse ones — boss-2's boots never form a solid 2x2 block there, and a single vial is one cell. Lowering the threshold below 15 fires on face and expression edges first, so keep 15 and 27x36. `DESATURATED` closes part of that gap from the other side: it compares chroma (colourfulness), not distance, on a finer 54x72 grid, so it catches boss-2's boots going deep red → muted brown (same hue, so `RECOLOURED` misses them). It still cannot see a single vial — too small for a 2x2 block at this grid; that one stays a visual check.

The ratio stays **0.6**. Measured 2026-11-22 on the boss-2 boot fade and the seed-7 roster (`#131`): the rejected `boss-2` `defeated` seed 7 render forms a solid block at **0.565** of lock chroma, so it fails at 0.6 and would pass at 0.55. The kept seed-1007 boots sit at **0.837**. The kept `boss-2` `smile` seed 7 sits at **0.632** and would fail if the ratio moved to 0.65. Of the 217 kept pngs in `temp/renders/regress/2026-11-21-final`, 149 have a vivid 2x2 block and **none** of those blocks is under 0.6 (closest is the leftover `character-2` `left_hand_on_thigh` file at 0.602, which is not a summary row; the closest summary row is `character-3` `defeated` seed 7 at **0.611**). 0.6 is the value inside that gap. It was not changed.

## 6. Regression runs with `regress.py`

`pipeline/src/assets/images/regress.py` drives `character_sheet.py` as a subprocess for every sheet, all expressions plus all poses the sheet can run, over several seeds (default 7, 23, 101), with `--report-json` per render, and writes `temp/renders/regress/<date>/summary.md` (gitignored draft): one table per sheet (rows = renders, columns = seeds), the SMEARED / RECOLOURED / DESATURATED / drift counts, retries, and wall time.

```
# list the jobs and planned renders without calling ComfyUI (GPU-free; also in just comfy-check and CI):
python3 pipeline/src/assets/images/regress.py --dry-run
# -> 44 job(s); 651 render(s)   (verified 2026-11-21; skip_seeds drop their renders)

# one sheet only:
python3 pipeline/src/assets/images/regress.py --sheet character-3 --dry-run
# -> character-3/expressions  seeds=[7,23,101]  states=[defeated, determined, eyes_closed, flustered, smile, teasing] ...  (verified)

# a real run (uses the GPU; the first full run on 2026-11-17 was 14 jobs / 246 renders / ~3.2 h):
python3 pipeline/src/assets/images/regress.py --date 2026-11-18
# also: --seeds 7,23  --max-drift 6  --out-root PATH
```

Read the summary as a regression table, not a verdict on the art: a cell that fails on one seed only (Character 3 seed 7 `eyes_closed`/`smile`) is a seed-specific render problem visible mostly by eye; a cell that fails on every seed is systematic. Report failing combinations on the agent bus; do not change sheets, presets or the workflow to make a cell pass.

For a quick roster overview — which concept lock-candidates (`*-combat.jpg`, `*-draft.jpg`, `*-allure-t1*.jpg`, `*-concept.jpg`, `*-concept-*.jpg` under `game/art/concepts`) have a sheet, a skeleton fit, runnable expressions/poses, a `notes` column (every behaviour-changing key: `skip_poses`, `skip_expressions`, `skip_seeds`, `face_keep_box`, `lock_box`, `recolour_ignore`, a `seed` override, `multi-figure` hint, `superseded` for draft locks with a `-concept` sibling, `derived from …` for skin-tone-derived locks whose source is then not listed), and the regress status — run `python3 pipeline/src/assets/images/sheet_status.py` (markdown table plus an unsheeted-locks list with a suggested sheet from the same concept directory; `--json` for scripts; GPU-free, also in `just comfy-check` and CI). The regress column counts only the state table of a run (not the Skin RGB table) and treats `skip` cells as ok, and reads as a status word: `N/M rows ok` (latest run), `N/M rows ok (<date>)` (newest run that includes the sheet), `not rendered` (sheeted, in no run yet), `unsheeted` (no sheet locks the candidate).

## 7. Do not game the checks

Do not change `_presets.json`, the workflow JSON, or the runner to make a report pass; record what the workflow got wrong and post it on the agent bus. The schemas and `test_character_sheet_schema.py` are the contract: `just comfy-check` (ruff, format, mypy, pyright, character tests, `run_batch.py --dry-run`) must stay green, and any new sheet or doc must pass `cd pipeline && uv run --no-project --with pytest --with pyyaml pytest test/test_banned_tags.py`.

## 8. `skip_expressions` vs `skip_seeds` vs `recolour_ignore` — when to use which

Three sheet keys look alike but answer different questions; all three show up in the `sheet_status.py` notes column.

- **`skip_expressions`** — the figure *cannot* show the expression at all. A faceless construct sets `["*"]` (`chime-heart-bell`, `ember-retort-still`; `--expression all` then renders the plain lock once); a single expression can be skipped by name (`hook-latch-retriever-allure-t1` skips `eyes_closed` because the glowing mask lenses stay lit). Names must be `"*"` or a `_presets.json`/sheet expression (schema test).
- **`skip_seeds`** — the expression *works*, but only on some seeds. Drop just those seeds per expression: `character-3` sets `{"eyes_closed": [7, 101]}` (only seed 23 closes the eyes with the crop tip intact, T48); `prelate-allure-t1-defiant` sets `{"smile": [23]}` (FaceDetailer tilts the chin sharply up on that seed). Seeds must be integers (schema test); a `skip` cell counts as ok in the roster. Put the evidence in `notes`.
- **`recolour_ignore`** — a part of the *picture* may legitimately differ from the lock, so the colour checks (RECOLOURED / DESATURATED / drift) leave those picture-fraction boxes out: `character-4` excuses the candelabra flames `[[0.88, 0.12, 1.0, 0.38]]` (18/18 ok), `graft-pavise-warden-allure-t1` the floor lantern `[[0.88, 0.72, 1.0, 0.88]]`, `necromancer-allure-t1` the staff orb and book glow. Boxes are ordered fractions 0..1 (schema test). Use it for background light sources only — never on a figure: a skin-tone change goes through a derived lock (`skin_lock.py`) plus re-pointing `lock`, not through tags or ignore boxes.

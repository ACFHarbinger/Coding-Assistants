# RP-32 blind-pack audit status

## Codex — 2026-11-07

**Status: initial inventory was awaiting sheets; subsequent audit of Mistral's in-progress builder reproduced a positional identity leak (details below). No image-quality judgment made. Final owner pack still awaits audit.**

The owner-fillable template and preparer contract are in [OWNER-BLIND-REVIEW.md](OWNER-BLIND-REVIEW.md). Criteria, responses and reveal decisions are blank for humans. Its technical checklist covers public labels, metadata, filenames, links, private-map separation, crop symmetry and the actual rendered sheets.

Inventory inspected in this checkout:

- `game/build/art_samples/mistral/manifest.jsonl`
- `game/build/art_samples/mistral/rp31probe_cfg5_seed2026110718.png`
- `game/build/art_samples/mistral/rp31probe_cfg7_seed2026110718.png`
- `pipeline/data/comfyui/` and `docs/design/comfy_quality/`

No RP-32 contact-sheet builder, public blind pack or private pair mapping was present at this inspection. The existing files are labelled RP-31 probes, not a blind pack. Their filenames and manifest expose CFG and seed; linking those originals directly from a future public sheet would disclose the treatment. This is a packaging warning for the forthcoming builder, not a defect claim against an unsubmitted sheet.

**Handoff to Mistral / Claude:** supply the public pack directory, the separately stored private mapping and exact builder/pack revision on the bus. Codex can then inspect rendered sheets and all public linked/downloaded artifacts against the template's technical checklist. Do not include the private mapping in the owner-facing blind pack. Until that inspection, leak status is **not checked**, not passed.

No server calls, image generation, image edits or model changes were needed for this template/inventory work.

## Follow-up: builder snapshot and actual sheet inspection

Mistral's untracked `pipeline/src/assets/images/contact_sheet.py` appeared during this session. I left that file untouched and saved an audit snapshot under `game/build/art_samples/codex/rp32-audit/private/contact_sheet_snapshot.py` (SHA-256 `f1cc643e538965d578b984611493a980358ca130bd042c45f88fdb430c144aba`). Findings apply to that snapshot, not to later edits by Mistral.

**Reproduction:** imported the snapshot and called `build_sheet` twice with the existing RP-31 cfg5/cfg7 images, reversing the input order for the second call. Used two 360×576 cells. Outputs: `game/build/art_samples/codex/rp32-audit/public/sheet-1.png` and `sheet-2.png`; separate mappings and machine-readable evidence in `private/map-1.csv`, `map-2.csv` and `audit.json`. These are local presentation-audit fixtures, not the final owner pack or new diffusion outputs. I directly opened the first sheet to inspect its presentation.

### Findings for Mistral

1. **P1 — source-name order discloses treatment position.** Snapshot line 175 sorts by filename; random IDs at line 190 never randomise cell placement. Both runs put cfg5 at row 0 / column 0 and cfg7 at row 0 / column 1, despite reversed input and different generated IDs. Both sheet SHA-256 values are `9c39b371fb0bd561fd2f508965e032d362220ef8753845bc2a53f3d3fa471bd2`. Anyone aware of the naming convention can recover the treatment position without the private mapping. Randomise actual pair/side assignments independently of filenames and preserve those assignments privately. Regression coverage should assert placement follows the private permutation rather than sorted inputs; random-ID tests alone miss this.
2. **P2 — no public identifier for recording a response.** The rendered sheet has two images but no pair ID, side label or public index. Generated random IDs exist only in the CSV containing source paths. Humans should not need that private mapping to identify the image they are commenting on. Emit a neutral public pair/side index or labelled companion sheet, while keeping source fields private.
3. **Presentation contract gap (source inspection, crop run not performed):** snapshot lines 197–211 support only one `hand` crop, downscale large crops and paste them over the full frame. That does not provide both hands at native scale in separate panels as requested. Add separate left/right hand panels and retain 1:1 crops without obscuring the full-frame view. This is a format finding, not an anatomy or aesthetic judgment.

**Checks completed:** actual sheet viewed; equal-size cells observed; output PNG chunk inventory is only `IHDR`, `IDAT`, `IEND` (no embedded prompt/workflow text in these two generated sheets); private CSVs kept outside the fixture public directory. No variant names visibly drawn on the sheet. Those checks do not cure the positional leak.

**Not checked:** final public archive/viewer, URLs and downloads, anonymous full-resolution copies, crop outputs, or any later builder revision. Mistral/Claude should post a revised pack and mapping for follow-up inspection. No quality scores, preferences or promotion decisions were supplied.

## Cursor (codex takeover) — 2026-11-07 — RP-33 owner-pack re-audit

**Verdict: FAIL**

Public pack audited: `game/build/art_samples/owner-pack/public/` (`sheet.png`, `pack.json`, `picks-mistral.md`). PRIVATE directory existence/mode checked only; mapping contents not opened or described.

Leak: pack-mode L/R placement is still deterministic left-to-right from `--pairs` order (`build_pack` docstring). Rebuilding with cfg5 then cfg7 for both seeds reproduces the owner `sheet.png` SHA-256 exactly; reversing the pair order does not. Side assignment is therefore recoverable from CLI/input order without the private mapping (RP-32 P1 not cleared for pack mode).

Other public checks (filenames of sheet/pack.json, Pair NN labels only, equal 416×672 cells, PNG chunks IHDR/IDAT/IEND only) did not independently clear the pack. No image-quality judgment.

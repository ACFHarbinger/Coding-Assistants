# Clip check thresholds — proposal for #113 (P0-6)

Status: **proposal**. The owner approves these before the `#99` pilot; the pilot's own
numbers then confirm or recalibrate them (advisory-then-gate, as recommended in
`kimi.md` question 1 option (b)). Measured 2026-11-21 by kimi (T79); read-only, no
generation. Harness: ffmpeg frame extraction at 2 fps (13 samples max) + the stills
checks from `game/tools/art/comfyui/character_sheet.py` (`colour_drift`,
`soft_cells`/`smeared`, `colour_patches`, `chroma_patches`), all PIL-based, GPU-free.

## 1. What was measured

- **The one existing clip**: `game/art/concepts/romance/seraphine-sabine/courtyard-aftermath-vial-pilot.mp4` (h264, 480×640, 24 fps, 145 frames ≈ 6 s) and its engine copy `.ogv` (Theora, same size), against the source still `courtyard-aftermath.jpg` (864×1152, same 3:4 aspect — no crop distortion in the comparison).
- **Static floor**: `character-1/neutral-locked.jpg` (locked) held static for 6 s and encoded both ways, measuring the codec noise floor. Raw repeated frames (no encode) score all-zero, sanity-passing the harness.

| metric | static floor .ogv | static floor .mp4 | pilot .mp4 | pilot .ogv |
| --- | --- | --- | --- | --- |
| drift vs source still (mean CIELAB, 27×36 grid) | 0.64 | 0.41 | med 5.48 / p95 5.78 / max 5.87 | med 6.65 / p95 6.78 / max 6.91 |
| smeared flag (solid 2×2 lost-detail block) | False | False | False | False |
| smear cells flagged (max) | 0 | 0 | 1 | 1 |
| recolour cells vs still (median) | 0 | 0 | 43 | 55 |
| desaturate cells vs still (median) | 0 | 0 | 35 | 35 |
| flicker (frame-to-frame mean CIELAB at 2 fps) | 0.00 | 0.00 | med 1.98 / p95 3.49 / max 3.69 | med 2.15 / p95 3.60 / max 3.84 |

## 2. What the numbers say

1. **The encode floor is negligible**: a static frame encoded to `.ogv` drifts 0.64 from itself and flickers 0.00. Every binding gate below is far above the floor, so codec noise never excuses a failure. Gates are measured on the `.ogv` (what the engine loads per the P0-4 check), which runs ~1 LAB and ~10 recolour cells hotter than the `.mp4` — another reason to gate the artefact the player sees.
2. **Drift-vs-still cannot be a pass/fail gate for clips.** The VC16-2 pilot — an existing, owner-watched clip — sits at 5.5–6.9 mean LAB from its source still, at and above the stills `--max-drift 6` that T79's task says not to reuse. The distance is dominated by *legitimate* motion (figures, vial, light change positions), not defects. It is recorded as an **advisory band**: a watched-acceptable take lands around 5–7; a take wildly outside the band in either direction (near-floor = possibly frozen; far above = possibly off-model) earns a human look, not an auto-fail.
3. **Recolour/desaturate cell counts vs the still are advisory only.** The pilot shows 35–72 cells purely from motion plus 480p downscale. The stills recipe (threshold 15 on a 2×2 block) counts "regions that changed", which is what motion does. These columns stay in the report for shape comparison across takes of the same template, not as gates.
4. **Flicker is the clean gate.** Floor 0.00; the pilot's frame-to-frame median 2.0–2.2, p95 3.5–3.6. It is reference-free and catches the defect class clips add over stills (strobing, temporal instability) that no per-frame-vs-still measure can see.
5. **The smeared flag ports from stills unchanged.** Lost *detail* (not colour) vs the lock stays near zero even with motion (pilot max 1 flagged cell, no 2×2 block). A solid 2×2 lost-detail block is a real defect signal at clip scale too.

## 3. Proposed starting gates (advisory until the `#99` pilot confirms)

Measured on the `.ogv`, frames sampled at 2 fps for the overnight net (12 fps for the pre-eye pass — see §4):

| check | proposed start | pilot reference | rationale |
| --- | --- | --- | --- |
| flicker, per take | median ≤ 2.5 **and** p95 ≤ 5.0 | med 2.15, p95 3.60 | pilot + ~15–40% headroom; a strobing take scores far above 5 (floor is 0) |
| smeared flag, any sampled frame | must be False | False (both codecs) | same semantics as stills; a 2×2 lost-detail block is a review trigger |
| smear cells, any sampled frame | ≤ 4 flagged cells | max 1 | 4× the pilot's worst; above that a human looks, not an auto-fail |
| drift vs source still | advisory band ~5–7 mean LAB; outside → human look | med 6.65 | band from the one watched take; not a gate (§2.2) |
| recolour/desat cells vs still | report only, no bound | 55 / 35 cells | motion-dominated (§2.3) |
| end-frame vs end still (FLF takes only) | reuse the stills report (`--max-drift 6`, smear, recolour, desat) on the last sampled frame vs the approved end still | n/a (VC16-2 has no end still) | first/last-frame takes end on approved pixels, so the stills gates apply there |

## 4. Method notes and open parameters

- **Sampling rate matters.** At 2 fps a single-frame glitch can hide between samples. Overnight net: 2 fps. Final pre-eye pass: sample at 12 fps and re-run flicker/smeared; the owner still watches the clip (the four-frame eye pass stays the gate; these are the fail-fast net under it).
- **All metrics are computed on the `.ogv`** the engine loads (`import_path`), not on the generator's intermediate output — per the adopted roadmap (compare what the player sees).
- **Flicker metric definition**: mean CIELAB difference between consecutive sampled frames over the 27×36 grid (the same `colour_cells` machinery as `colour_drift`). If a later take resamples or re-times, the metric stays valid because it is per-frame-pair.
- **Reference still**: the clip sheet's `source` field names it; a take whose source still is missing cannot run the vs-still columns and is flicker/smeared-only.
- **One clip is not a calibration set.** These numbers bound "known watchable" (VC16-2) and "known static" (the floor). The `#99` pilot must re-run this harness; if its watched-acceptable numbers disagree with §3, §3 changes before any gate binds.

## 5. #116 guard coverage (with Mistral, T80b)

Question: does the deny-file guard cover clip prompt and clip tag/catalogue files when
they appear? Findings (guard read-only; the four protected files are unchanged):

1. **File-type coverage: already total, no change needed.** Both guard invariants walk `git ls-files` with no extension allowlist — every newly tracked clip sheet, prompt JSON, catalogue, or manifest is scanned from its first commit.
2. **Match semantics are line-based, per the owner's spec**: invariant 2 fails any tracked text file whose *whole normalized line* equals a deny entry (a one-tag-per-line catalogue is covered; a tag embedded mid-line in JSON is not — same as today's stills sheets, where embedded tags are screened at call sites by `banned_tags.check()`, not by the guard). Clip runners must therefore screen embedded tag lists with `banned_tags.check()` exactly like the stills pipeline; that is a call site in the clip tool, not a guard change.
3. **Nothing in the four protected files needs to change for clips.** If the owner ever wants embedded-tag scanning inside the guard, that is a spec change to the guard test itself — post it for approval; my recommendation is not to (call sites cover it; the line-based spec avoids false positives).
4. Minor observation, no action: invariant 1 (only the module opens the deny file) scans `.py` only; a shell/config file naming the deny path would not trip it. Leave as-is unless the owner wants the extension set widened — that too is a protected-file edit.

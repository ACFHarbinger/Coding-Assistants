# Advisory Character-Artist Pre-Check: `measured-cut` Takes 1–3 (T91)

**Reviewer:** Gemini (independent reviewer; did not generate these takes).
**Status:** **Advisory only** — the owner watching every frame is the eye-pass gate; this reviewer does not lock any take.
**Source still:** `game/art/concepts/cards/measured_cut-locked.jpg` (`ai-register.csv` row `51`, `864×1152`, sha256 `4edc7273…`).
**Approved template (`game/tools/art/comfyui/clips/prompts/measured-cut.json`):** 4 s, 16 fps, camera still, one action — *"She draws the short blade in her right hand a short way back along the line it already points then extends it forward again. Her left hand stays empty and relaxed. Hair and the open skirt move only with that shift. The camera stays still."*
**Inspection artifacts (extracted from the engine `.ogv` files):** `temp/renders/clips/measured-cut/gemini_t91/{take1,take2,take3}_{4frames,crops,blade_sweep}.png` (frames `0`, `21`, `43`, `64` of `65`).

---

## Summary Comparison

| Take | `.ogv` file (`480×640`, 16 fps, 65 f) | Size | Identity & cel look | Blade length | Hands | Motion vs template | Advisory call |
| --- | --- | ---: | --- | --- | --- | --- | --- |
| **Take 1** | `measured-cut_blade-ready_seed7_fast.ogv` | 1.20 MB | Holds (`f0`–`f43`); slight brow/shoulder stretch (`f64`) | **FAIL** — grows into a long sword (~2.2×) exiting right edge (`f64`) | Left hand collapses into navy skirt edge (`f64`) | Huge wide cross-body sweep instead of along-the-line shift; camera still | **Reject** |
| **Take 2** | `measured-cut_v2_seed7_fast.ogv` | 1.18 MB | **Best** — face, outfit, room rock-solid (`f0`–`f64`) | **Closest** — short dagger on `f0`/`f21`/`f64`, slight ~1.3× stretch on `f43` | Right grip solid; left hand stays separate (tucks slightly near thigh on `f64`) | Drops to hip (`f21`–`f43`), then sweeps across waist (`f64`); camera still | **Best of 3** (still off-template arc; candidate if testing 20-step) |
| **Take 3** | `measured-cut_v2_seed23_fast.ogv` | 1.10 MB | Strong — crisp cel colour & room (`f0`–`f64`) | **FAIL (mild)** — stretches ~1.4× into long knife (`f43`–`f64`, stays in frame) | **Best left hand** (relaxed, well-formed `f0`–`f64`); right grip clean | Cleaner horizontal arc, still crosses chest instead of along-the-line; camera still | **Runner-up** (blade length drift on `f43`–`f64`) |

---

## Take 1 — `measured-cut_blade-ready_seed7_fast.ogv`

```text
CLIP PRE-CHECK (ADVISORY — NOT THE GATE)
  source still (path + register row): game/art/concepts/cards/measured_cut-locked.jpg (row 51)
  model or service, licence, seed (or "unknown"): Wan 2.2 14B local I2V (fast 4-step branch), Apache-2.0, seed 7
  import_path (.ogv): temp/renders/clips/measured-cut/measured-cut_blade-ready_seed7_fast.ogv
  duration_s / fps: 4.06 s (65 frames) / 16 fps
  template the owner approved (length, framing, one action): 4 s, full-body static camera, draw short blade back along its pointing line and extend forward again; left hand empty and relaxed.

Four frames (start f0, 1/3 f21, 2/3 f43, end f64), each against the source still:
  Frame f0 (start):
    Identity (face, hair, costume, palette): Exact match to source still.
    Hands: Clean 5-finger grip on right; relaxed open left hand.
    Props that must stay: Present, exact short dagger length.
    Framing versus the approved template: Exact match.
    Camera move that was not asked for: No (static).
    Coverage versus the source still: Same.

  Frame f21 (1/3):
    Identity (face, hair, costume, palette): Holds cleanly; ponytail lifts slightly.
    Hands: Right hand holds hilt cleanly; left hand fingers splay slightly stiffly.
    Props that must stay: Present, but blade begins lengthening as arm lifts up-left and tip exits left frame edge.
    Framing versus the approved template: Arm rises higher than requested along-the-line pullback.
    Camera move that was not asked for: No (static).
    Coverage versus the source still: Same.

  Frame f43 (2/3):
    Identity (face, hair, costume, palette): Face, outfit, and tatami room hold cleanly.
    Hands: Right hand crosses in front of chest; left hand stays empty, slightly stiff.
    Props that must stay: Present, foreshortened across torso.
    Framing versus the approved template: Wide cross-body sweep instead of along-the-line motion.
    Camera move that was not asked for: No (static).
    Coverage versus the source still: Same.

  Frame f64 (end):
    Identity (face, hair, costume, palette): Brow furrows slightly; right jacket shoulder stretches right; room still holds.
    Hands: Right grip holds; LEFT HAND flattens and merges against the navy skirt edge.
    Props that must stay: BROKEN — short dagger has elongated into a long sword (~2.2x length) exiting the right frame edge.
    Framing versus the approved template: Arm fully extended across body to far right.
    Camera move that was not asked for: No (static).
    Coverage versus the source still: Same.

Across the four frames:
  Flicker (line boil, hair, filigree, glow): Low (Kimi T89 12 fps: med 1.09, p95 1.78, smeared False). Minor Theora softening on magenta heart-bra trim and shoji lattice.
  Loop seam (first vs last; or "not a loop"): Not a loop (arm starts far left, ends far right).
  Player size: Inspected on the 480x640 .ogv (full-frame and zoomed crops); blade growth and left-hand skirt collapse are obvious even at small card size.

Failures, in words: Short dagger grows into a long sword exiting the right edge by f64; left hand collapses into the skirt edge on f64; right arm sweeps across the entire body instead of shifting along its original line.
Reviewer does not lock this take.
```

---

## Take 2 — `measured-cut_v2_seed7_fast.ogv`

```text
CLIP PRE-CHECK (ADVISORY — NOT THE GATE)
  source still (path + register row): game/art/concepts/cards/measured_cut-locked.jpg (row 51)
  model or service, licence, seed (or "unknown"): Wan 2.2 14B local I2V (fast 4-step branch, v2 length-locked prompt), Apache-2.0, seed 7
  import_path (.ogv): temp/renders/clips/measured-cut/measured-cut_v2_seed7_fast.ogv
  duration_s / fps: 4.06 s (65 frames) / 16 fps
  template the owner approved (length, framing, one action): 4 s, full-body static camera, draw short blade back along its pointing line and extend forward again; left hand empty and relaxed.

Four frames (start f0, 1/3 f21, 2/3 f43, end f64), each against the source still:
  Frame f0 (start):
    Identity (face, hair, costume, palette): Exact match to source still.
    Hands: Clean 5-finger grip on right; relaxed open left hand.
    Props that must stay: Present, exact short dagger length.
    Framing versus the approved template: Exact match.
    Camera move that was not asked for: No (static).
    Coverage versus the source still: Same.

  Frame f21 (1/3):
    Identity (face, hair, costume, palette): Face, hair, blazer, heart bra/panties, skirt, and room stay on-model.
    Hands: Both hands clean and well-separated.
    Props that must stay: Present, stays a short dagger as arm lowers toward right hip.
    Framing versus the approved template: Arm lowers downward instead of pulling back along the original line.
    Camera move that was not asked for: No (static).
    Coverage versus the source still: Same.

  Frame f43 (2/3):
    Identity (face, hair, costume, palette): Very stable face, outfit, and shoji room.
    Hands: Right hand holds hilt cleanly near lower hip; left hand empty and separated.
    Props that must stay: Present, but blade elongates slightly (~1.3x source length) at lowest point of swing.
    Framing versus the approved template: Arm down at hip instead of along-the-line shift.
    Camera move that was not asked for: No (static).
    Coverage versus the source still: Same.

  Frame f64 (end):
    Identity (face, hair, costume, palette): Face, hair, costume, and room stay remarkably faithful to lock.
    Hands: Right grip clean (slight knuckle softening); left hand stays separate from skirt (tucks closer to thigh, no merge).
    Props that must stay: Present — returns to clean short-dagger proportions (~1.1x source), well inside frame.
    Framing versus the approved template: Arm ends swept across lower chest/waist pointing right.
    Camera move that was not asked for: No (static).
    Coverage versus the source still: Same.

Across the four frames:
  Flicker (line boil, hair, filigree, glow): Low; flat cel colours and shoji lines stay steady; mild Theora softness on magenta bra trim.
  Loop seam (first vs last; or "not a loop"): Not a loop.
  Player size: Inspected on the 480x640 .ogv; overall silhouette, face, and dagger read cleanly at card/player size, with only the f43 low-swing stretch noticeable on close inspection.

Failures, in words: Right arm drops to the hip and sweeps across the waist rather than shifting along the original line; blade stretches ~1.3x at f43 before recovering to short-dagger length at f64. Best of the three takes for identity and blade restraint.
Reviewer does not lock this take.
```

---

## Take 3 — `measured-cut_v2_seed23_fast.ogv`

```text
CLIP PRE-CHECK (ADVISORY — NOT THE GATE)
  source still (path + register row): game/art/concepts/cards/measured_cut-locked.jpg (row 51)
  model or service, licence, seed (or "unknown"): Wan 2.2 14B local I2V (fast 4-step branch, v2 length-locked prompt), Apache-2.0, seed 23
  import_path (.ogv): temp/renders/clips/measured-cut/measured-cut_v2_seed23_fast.ogv
  duration_s / fps: 4.06 s (65 frames) / 16 fps
  template the owner approved (length, framing, one action): 4 s, full-body static camera, draw short blade back along its pointing line and extend forward again; left hand empty and relaxed.

Four frames (start f0, 1/3 f21, 2/3 f43, end f64), each against the source still:
  Frame f0 (start):
    Identity (face, hair, costume, palette): Exact match to source still.
    Hands: Clean right grip; relaxed left hand.
    Props that must stay: Present, exact short dagger length.
    Framing versus the approved template: Exact match.
    Camera move that was not asked for: No (static).
    Coverage versus the source still: Same.

  Frame f21 (1/3):
    Identity (face, hair, costume, palette): Face, outfit, and room hold cleanly.
    Hands: Both hands clean; right hand rotates inward toward camera.
    Props that must stay: Present, foreshortened straight toward camera (reads as short stub).
    Framing versus the approved template: Begins horizontal sweep across torso.
    Camera move that was not asked for: No (static).
    Coverage versus the source still: Same.

  Frame f43 (2/3):
    Identity (face, hair, costume, palette): Face, outfit, and room hold cleanly.
    Hands: Right grip clean across upper chest; left hand hangs naturally at side (cleanest left hand of all 3 takes).
    Props that must stay: Present, but blade lengthens ~1.4x into a long combat knife pointing right.
    Framing versus the approved template: Sweeps horizontally across upper chest instead of along original line.
    Camera move that was not asked for: No (static).
    Coverage versus the source still: Same.

  Frame f64 (end):
    Identity (face, hair, costume, palette): Face, hair, costume, and room stay on-model.
    Hands: Right grip clean; left hand relaxed and well-formed at her side.
    Props that must stay: Present, remains ~1.4x longer than source dagger (stays inside frame).
    Framing versus the approved template: Arm extended across chest pointing right.
    Camera move that was not asked for: No (static).
    Coverage versus the source still: Same.

Across the four frames:
  Flicker (line boil, hair, filigree, glow): Low; crisp flat cel colour and static room.
  Loop seam (first vs last; or "not a loop"): Not a loop.
  Player size: Inspected on the 480x640 .ogv; left hand and horizontal motion read cleaner than Take 2, but the elongated knife on f43–f64 is visible at player size.

Failures, in words: Blade grows ~1.4x longer on f43–f64; right arm sweeps horizontally across her chest instead of moving back and forward along its original pointing line.
Reviewer does not lock this take.
```

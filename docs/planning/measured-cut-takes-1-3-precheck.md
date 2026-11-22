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

---

## Sprint 17 Addendum — All Six Takes Compared (T97)

**Owner verdict (decision 33):** *"still too awkward looking ... not good to go"* — none of the six takes is a keeper. Below is the unified 6-take comparison (blade-to-hand ratio where source `f0` dagger blade from guard to tip ≈ **`1.3×`** fist length, left-arm drift, and what reads as awkward in timing/ease/pose/hand-arm), followed by the §4 pre-checks for the three new takes (`proplock`, `tight`, `v2 20-step`).
**Inspection artifacts:** `temp/renders/clips/measured-cut/compare_t95_measured-cut.png`, `temp/renders/clips/measured-cut/gemini_t97/{proplock,tight,v2_20step}_sweep.png`.

| Take (`.ogv`, `480×640`, 16 fps, 65 f) | Size | Blade / hand ratio (start / peak / end) | Left-arm drift | What reads as awkward (timing, ease, pose, hand/arm) |
| --- | ---: | --- | --- | --- |
| **1. `blade-ready_seed7_fast`** | 1.20 MB | `1.3×` / **`3.0×+`** / **`3.0×+`** | Splays (`f21`/`f43`), collapses into skirt (`f64`) | Huge unmotivated windmill sweep from far left to far right on a frozen mannequin torso; blade balloons into a sword exiting the frame; left hand dies against the skirt. |
| **2. `v2_seed7_fast`** | 1.18 MB | `1.3×` / **`1.8×`** (`f43`) / **`1.5×`** | Minimal; tucks near thigh (`f64`), no merge | Right arm limply drops down to the hip (`f21`–`f43`) then drags across the waist (`f64`) like a puppet hinge with zero shoulder/torso weight shift or anticipation. |
| **3. `v2_seed23_fast`** | 1.10 MB | `1.3×` / **`1.9×`** (`f43`–`f64`) / **`1.9×`** | **Cleanest** — stays relaxed at side (`f0`–`f64`) | Wrist twists awkwardly straight at the camera (`f21`) then snaps horizontally across the chest (`f43`–`f64`) with a rigid shoulder and visible blade growth. |
| **4. `proplock_seed7_fast`** | 0.99 MB | `1.3×` / **`1.4×`** / **`1.4×`** | Drifts slightly outward (`f43`–`f64`), intact | **Too passive / deflated:** right arm simply droops down to her right hip and stops dead (`f21`→`f64`); zero draw-back, zero combat intent, statue-still torso. |
| **5. `tight_seed7_fast`** | 0.99 MB | `1.3×` / **`1.4×`** / **`1.4×`** | Drifts slightly outward (`f43`–`f64`), intact | Nearly identical droop to `proplock`, plus an awkward inward/reverse-grip wrist twist on `f21`, ending pointing straight at the floor; feels robotic. |
| **6. `v2_seed7_20step`** | 0.87 MB | `1.3×` / **`1.5×`** (`f43`) / **`1.4×`** | Slight inward tuck (`f43`–`f64`), intact | **Best rendering quality** (lowest drift `4.58`, crispest cel lines, cleanest short-dagger end frame), **but** on `f21`–`f43` the right wrist flips awkwardly downward across her belly before poking right at `f64` with zero shoulder/chest follow-through. |

### Take 4 — `measured-cut_proplock_seed7_fast.ogv`

```text
CLIP PRE-CHECK (ADVISORY — NOT THE GATE)
  source still (path + register row): game/art/concepts/cards/measured_cut-locked.jpg (row 51)
  model or service, licence, seed (or "unknown"): Wan 2.2 14B local I2V (fast 4-step branch, prop-lock prompt), Apache-2.0, seed 7
  import_path (.ogv): temp/renders/clips/measured-cut/measured-cut_proplock_seed7_fast.ogv
  duration_s / fps: 4.06 s (65 frames) / 16 fps
  template the owner approved (length, framing, one action): 4 s, full-body static camera, draw short blade back along its pointing line and extend forward again; left hand empty and relaxed.

Four frames (start f0, 1/3 f21, 2/3 f43, end f64), each against the source still:
  Frame f0 (start): Identity, hands, and short dagger (~1.3x hand length) match source still; camera static; coverage same.
  Frame f21 (1/3): Identity and room hold; right arm begins drooping downward toward hip; blade stays short (~1.3x); left hand slightly stiff; camera static; coverage same.
  Frame f43 (2/3): Right arm hangs down beside right thigh with dagger pointing down-right (~1.4x hand length); left arm drifts slightly outward; torso/head frozen; camera static; coverage same.
  Frame f64 (end): Right arm stays parked at hip pointing down (~1.4x hand length); left arm held slightly out; zero draw-back or forward extension ever happens; camera static; coverage same.

Across the four frames:
  Flicker (line boil, hair, filigree, glow): Very low (Kimi T95 12 fps: motion 0.54 STATIC, flicker med 0.54, p95 0.92).
  Loop seam (first vs last; or "not a loop"): Not a loop (starts raised, ends drooped at hip).
  Player size: Inspected on 480x640 .ogv; prop stays locked in size, but the deflated arm droop reads as awkward and lifeless at player size.

Failures, in words: Prop-lock phrasing kept the dagger length constant (~1.3x–1.4x), but killed the requested combat motion — the arm simply droops to her side on a rigid torso.
Reviewer does not lock this take.
```

### Take 5 — `measured-cut_tight_seed7_fast.ogv`

```text
CLIP PRE-CHECK (ADVISORY — NOT THE GATE)
  source still (path + register row): game/art/concepts/cards/measured_cut-locked.jpg (row 51)
  model or service, licence, seed (or "unknown"): Wan 2.2 14B local I2V (fast 4-step branch, tight prompt), Apache-2.0, seed 7
  import_path (.ogv): temp/renders/clips/measured-cut/measured-cut_tight_seed7_fast.ogv
  duration_s / fps: 4.06 s (65 frames) / 16 fps
  template the owner approved (length, framing, one action): 4 s, full-body static camera, draw short blade back along its pointing line and extend forward again; left hand empty and relaxed.

Four frames (start f0, 1/3 f21, 2/3 f43, end f64), each against the source still:
  Frame f0 (start): Exact match to source still (~1.3x hand length); camera static; coverage same.
  Frame f21 (1/3): Right arm drops downward with an awkward inward wrist twist; blade stays short (~1.3x); left hand open; camera static; coverage same.
  Frame f43 (2/3): Right arm hangs near thigh pointing down (~1.4x); left arm drifts slightly outward; torso completely rigid; camera static; coverage same.
  Frame f64 (end): Right arm parked vertically at thigh pointing straight down (~1.4x); zero extension or combat readiness; camera static; coverage same.

Across the four frames:
  Flicker (line boil, hair, filigree, glow): Very low (Kimi T95 12 fps: motion 0.54 STATIC, flicker med 0.54, p95 0.93).
  Loop seam (first vs last; or "not a loop"): Not a loop.
  Player size: Inspected on 480x640 .ogv; looks nearly static aside from the awkward arm droop and f21 wrist twist.

Failures, in words: Dagger length holds (~1.3x–1.4x), but motion fails the template — right arm twists awkwardly at f21 and droops vertically to her side on a frozen body.
Reviewer does not lock this take.
```

### Take 6 — `measured-cut_v2_seed7_20step.ogv`

```text
CLIP PRE-CHECK (ADVISORY — NOT THE GATE)
  source still (path + register row): game/art/concepts/cards/measured_cut-locked.jpg (row 51)
  model or service, licence, seed (or "unknown"): Wan 2.2 14B local I2V (20-step branch, v2 prompt), Apache-2.0, seed 7
  import_path (.ogv): temp/renders/clips/measured-cut/measured-cut_v2_seed7_20step.ogv
  duration_s / fps: 4.06 s (65 frames) / 16 fps
  template the owner approved (length, framing, one action): 4 s, full-body static camera, draw short blade back along its pointing line and extend forward again; left hand empty and relaxed.

Four frames (start f0, 1/3 f21, 2/3 f43, end f64), each against the source still:
  Frame f0 (start): Exact match to source still (~1.3x hand length); camera static; coverage same.
  Frame f21 (1/3): Identity, cel outlines, and room are the sharpest of all 6 takes; right wrist rotates downward in place (~1.4x blade); left hand relaxed; camera static; coverage same.
  Frame f43 (2/3): Right forearm crosses inward over lower chest with wrist bent awkwardly downward (blade pointing down across belly, ~1.5x); left hand tucks slightly closer to hip; shoulders/torso still frozen; camera static; coverage same.
  Frame f64 (end): Right arm extends horizontally right with the cleanest short-dagger silhouette (~1.4x) and crispest fingers of all 6 takes; left hand stays separate; face and room rock-solid; camera static; coverage same.

Across the four frames:
  Flicker (line boil, hair, filigree, glow): Lowest flicker/drift of all 6 takes (Kimi T95 12 fps: motion 0.60 STATIC, flicker med 0.60, p95 0.97, drift 4.58).
  Loop seam (first vs last; or "not a loop"): Not a loop.
  Player size: Inspected on 480x640 .ogv; line art and dagger length hold cleanly at player size, but the awkward f21–f43 wrist-flip across her belly and statue-still shoulders still read unnatural.

Failures, in words: Visually the cleanest render (20-step kills the fast-branch blade bloat and outline fuzz), but the arm trajectory is awkward (downward wrist flip across the stomach on f21–f43 before extending right on f64, with zero shoulder/torso easing or counter-motion).
Reviewer does not lock this take.
```

# Wan 2.2 Prompt Guide for Stable Props and Flat Cel Colour

**Status:** Working guide (Sprint 16, T91), grounded in `measured-cut` Takes 1–3 (`temp/renders/clips/measured-cut/`, Wan 2.2 14B local I2V, fast 4-step branch) and cel-shaded Wan 2.2 practice. This is guidance, not a repo rule; all prompt files must still pass the repo's deny-file guard (`banned_tags.check()`).

---

## 1. What Takes 1–3 proved on our own art

1. **Flat cel colour and static rooms already hold well.** All three takes kept the anime cel palette, dark ink outlines, face identity, and tatami/shoji room rock-solid from frame 0 to frame 64 — largely because the prompt kept the camera explicitly static (*"The camera stays still"*) and did not ask for lighting or mood changes.
2. **Prop-length drift is driven by vocabulary + motion budget.**
   - Take 1 called the weapon *"the short blade"* and gave a 4-second (65-frame) pull-and-extend arc → Wan 2.2's anime sword-slash prior took over and stretched the dagger into a ~2.2× long sword exiting the frame.
   - Takes 2–3 (v2 length-locked prompt) dramatically cut that growth — Take 2 ended at ~1.1× dagger length — proving that explicit size/proportion anchoring works, even on the fast 4-step branch.
3. **4 seconds (65 frames) invites unsolicited second motions.** When a small gesture finishes in ~1.5 seconds, Wan 2.2 fills the remaining frames by sweeping the arm across the body (all three takes turned a small along-the-line shift into a full left-to-right cross-body sweep).

---

## 2. What to say

- **Name the exact small object and anchor its size to a body part.** Say *"small pocket dagger shorter than her hand"* or *"short 15 cm knife"* — never bare *"blade"* or *"sword"*, which pulls katana/longsword priors.
- **Anchor what does NOT move.** Explicitly state *"her torso, legs, and free left hand stay still; her right elbow stays in place, only her wrist tilts slightly."* In Takes 1–3, saying *"The camera stays still"* locked the camera 3/3 times; the same explicit lock helps hands and shoulders.
- **Keep one micro-action per 2–3 second beat.** For a subtle combat-card or portrait beat, target **33–49 frames (2–3 s at 16 fps)** or describe slow, continuous motion (*"slow steady breathing, gentle hair sway in the breeze, slight wrist turn"*). Use shorter clips rather than stretching one small gesture across 4–5 seconds.
- **Carry the cel style lock explicitly and briefly.** *"Flat 2D anime cel shading, crisp uniform dark ink outlines, unchanged warm lighting and flat colour palette."* Because Theora `.ogv` softens fine detail and bands gradients, flat cel fills survive `.ogv` encoding far better than soft airbrushed shading.
- **Describe only what IS in the still.** Carry the stills guide's rule into motion: name the exact prop and hand posture visible in frame 0 rather than inventing new props or off-screen contacts.

---

## 3. What NOT to say

- **Do not use vague weapon words (`blade`, `weapon`, `slash`, `strike`, `swing`) on a small held prop.** Those trigger wide martial-arts arcs and weapon elongation.
- **Do not argue with the default in the positive prompt.** Writing *"the knife does not turn into a sword"* puts *"sword"* into the text encoder. Describe only the short knife staying fixed in size and grip.
- **Do not add photographic/3D/cinematic buzzwords.** Avoid *"cinematic lighting"*, *"volumetric light"*, *"depth of field"*, *"bokeh"*, *"realistic metal reflections"*, *"3D"*, *"motion blur"*, *"dramatic camera pan/zoom"*. They break our Illustrious flat-cel look, add high-frequency shimmer that trips flicker gates, and degrade badly under Theora `.ogv`.
- **Do not stack multiple actions in one beat.** One camera idea (usually static) + one small physical movement. If a scene needs a second pose, cut to a second short clip or use the optional first/last-frame route with an approved end still.
- **Do not include any terms screened by the repo's deny list.** Screen every clip prompt file with `banned_tags.check()` before committing.

---

## 4. Recommended negative prompt (motion & cel hygiene)

Keep the negative prompt focused strictly on Wan 2.2 motion/rendering defects (not content rules):

```text
morphing weapon, elongating blade, changing knife size, extra fingers, fused hands, camera pan, camera zoom, 3D shading, photorealistic, soft airbrush, blurry ink lines, flickering light, colour shift
```

---

## 5. Practical workflow (fast → 20-step)

1. **Draft a 2–3 s or 4 s beat** with one micro-action, static camera, and body-anchored prop size. Screen the prompt file with `banned_tags.check()`.
2. **Explore on the fast 4-step branch** (`480×640`, 1–2 seeds) via `clip_run.py --owner-go`, encode to `.ogv`, and run `clip_metrics.py --final` (12 fps) + 4-frame `.ogv` pre-check (`f0`, `1/3`, `2/3`, end) with zoomed face/hand/prop crops.
3. **Promote only prop-stable takes** to the **20-step branch** (for cleaner line art and finger fidelity). If a beat genuinely needs a large start-to-end pose change without drifting mid-clip, switch to the optional **first/last-frame** route with an owner-approved end still.

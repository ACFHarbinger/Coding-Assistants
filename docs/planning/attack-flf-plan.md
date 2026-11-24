# Attack via first/last frame: plan and end-still prompts (T207, Claude)

**Date:** 2026-11-24. **Status:** plan only. Nothing is generated, downloaded or registered. Every end still below needs the owner's go and the owner's acceptance before any sheet may set `source.end_still` (see `docs/planning/measured-cut-end-still-brief.md` and `clip-lessons.md`).

## Why this route

Prompt-only strikes, hand-placed poses, mocap Fun Control and the cut-out rig all failed on full-body swings. FX over a static idle was rejected because the hand did not move; the arm-region warp (T195/T197) moves the hand but flexes the background a little. First/last frame is the remaining route that lets Wan move the body between two accepted poses, so the pixels at both ends are ones the owner has approved. The earlier lesson still applies: **a small delta per clip.** Take 1 of measured-cut turned a long reach into a swept arm and a merged left hand. So the end still must be a modest pose change, and a bigger attack is a chain of clips.

## Recommendation (for the owner to accept or change)

1. **End-still delta per character: "strike peak, arm only".** The right (weapon or shield) arm reaches the peak of the move; torso, head, feet, and the other hand stay where the lock has them. This is the same delta the arm-region warp already shows, so the owner can compare the two on the same character.
2. **Make the end still by Krita paint-over of a copy of the lock** (keeps accepted pixels). Local ComfyUI img2img at low denoise is the second option, only if the owner asks.
3. **Compare against the warp first.** If the owner judges the warp clips acceptable for block/advance, the end stills may not be needed for those two. Decide after the warp review task.
4. **Order:** measured-cut first (has a storyboard and a Pose 3 spec, `measured-cut-beat-storyboard.md`), then strike, block, advance.

## Per character: the two frames

Start frame = the locked still, unedited. Prompts below describe the end frame only. They are written for a Krita brief or a low-denoise img2img; they never name a tier, and the screening of any prompt stays with Kimi and Mistral (`banned_tags.check()`) before use.

| character | start (lock) | end still, what changes | what must not change |
| --- | --- | --- | --- |
| measured-cut | `game/art/concepts/cards/measured_cut-locked.jpg` | right arm extended forward along the dagger's existing line, wrist turned so the blade points slightly down-left; follow Pose 3 in `measured-cut-beat-storyboard.md` | face, hair, costume, left hand open and separate from the skirt, room, camera; dagger stays shorter than the open hand |
| strike | `game/art/concepts/cards/strike-locked.jpg` | weapon arm at the peak of a forward cut, blade angled down, body weight unchanged | face, costume, other hand, background, one weapon only |
| block | `game/art/concepts/cards/block-locked.jpg` | shield raised a little higher and angled outward, shield arm slightly more bent | face, hair, costume, free hand, starfield background, shield shape and rim |
| advance | `game/art/concepts/cards/advance-locked.jpg` | leading arm and weapon forward, cloak edge lifted a little behind | face, costume, free hand, background, weapon length |

### Prompt template for an img2img or Krita brief

> "Same woman, same costume, same room and camera as the reference image. Only change: her <weapon/shield> arm moves to <peak position from the table>. Keep her face, hair, torso, legs, free hand and the background exactly as in the reference. One <weapon>, normal length. No extra limbs, no second object, no camera move."

### Acceptance checklist (use per end still)

- Stills drift/smear/recolour/desat report against the lock is close; the difference is the arm only.
- One woman, one weapon or shield, free hand empty and clear of the body.
- Owner accepts it in the dashboard before it is named `source.end_still` or registered.

## Clip settings once an end still is accepted

Sheet route `first_last_frame`, fast branch first (4-step), 81-frame cap, loop crossfade per `loop_seam.py`. Keep the take at 1 s of motion plus the idle tail so it joins the idle loop. Run one seed first; judge before more seeds.

## Open decisions for the owner

1. Compare the three warp clips first, or go straight to end stills?
2. Krita paint-over by you, or local img2img by me at low denoise?
3. Which character after measured-cut?

# Short AI Animations Guide

A working reference for short scene clips on Project Rogue Play: image-to-video from locked key art, framing, style lock, and the review loop. It will be updated as this project learns its own lessons, the same way the other art guides are.

This guide sits next to the [Image Generation and HITL Art Pipeline Guide](image_generation_and_hitl_art_pipeline_guide.md), the [Poses and Romance Scenes Guide](poses_and_romance_scenes_guide.md), the [Art Bible](../../bibles/art_bible.md), and the [AI Game Development Guide](../ai_game_development_guide.md). Those own stills, pose language, what may ship, and the broader AI production loop. This one owns motion.

> **This is a guide, not a rulebook.** Everything here is guidance drawn from the linked sources and from this project. Adapt it when results say otherwise. Project rules, where they exist, live outside guide files. Content tiers (T0 / T1 / T2) and what may ship are owned by the [Game Design Document](../../game_design_document.md) and the [Art Bible](../../bibles/art_bible.md); clips follow the same tiers as the stills they come from.

---

## Contents

- [1. How to use this guide](#1-how-to-use-this-guide)
- [2. Keep the clips short](#2-keep-the-clips-short)
- [3. Start from locked key art](#3-start-from-locked-key-art)
- [4. Framing](#4-framing)
- [5. Locking a style](#5-locking-a-style)
- [6. Tools (leads, not locks)](#6-tools-leads-not-locks)
- [7. Review loop](#7-review-loop)
- [8. Lessons learned](#8-lessons-learned)
- [9. Sources](#9-sources)

---

## 1. How to use this guide

Use this before a clip round, the same way the stills guide is used before an image round: draft a template, wait for approval, generate, describe honestly, then lock only with the owner's say-so.

The planned use is short clips for story scenes, romance scenes, boss or stage introductions, and other presented moments — not a long film, and not a substitute for in-engine animation of gameplay itself. Where those clips live in a Godot build (player, format, streaming versus packed files) is still an open production choice; this guide covers how to make and accept the clips.

## 2. Keep the clips short

Long-form generated video tends to lose identity, costume, and framing as the clip runs. This project's working preference is a short clip per beat, cut together if a scene needs more than one shot.

Public reference lengths, not a required duration:

- The two [suji_pop](https://x.com/suji_pop/status/2122685661077725332) study clips are about 30 seconds each (30,133 ms and 30,433 ms on the posts themselves).
- The jam asked for a 30–60 second *gameplay trailer*, which is a different object from an in-game scene clip ([jam page](https://itch.io/jam/2026-epic-ai-megajam)).
- Astra's prologue lists three cinematics beside four battles and a final boss. That is a useful scope for a slice: a few presented moments, not a feature-length reel ([Astra](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse)). The public page does not give those clips' lengths.

Prefer one camera idea and one action per clip (a turn, a look, cloth or hair in light, a short walk to the barre). If the scene needs a change of setup, cut to a second short clip rather than asking one generate to cover the whole scene.

## 3. Start from locked key art

Start from a still the owner has already locked — a combat card, an allure still, a portrait, a room — and ask the video model to move that image, rather than inventing the character from a text prompt. Identity holds up better when the face, costume, and palette are already decided in pixels.

This matches how the stills pipeline already works: a favourite image is reused as an edit reference, and a character is not re-rolled from scratch once the look is locked. See the stills guide for reference-image edits.

When the first frame drifts (a hook becomes a hand, a mask becomes a face, a palette shifts), treat that as a failed take, the same way a still that breaks a lock is failed. Re-run from the locked image, or take a later still and edit, rather than "fixing" the character in motion.

A's public how-we-made page records a useful stills prompt habit that also helps clips: if a model keeps applying a default look, rewrite the sentence so it names only what the character does wear, instead of arguing with the default ([A, how we made it](https://html-classic.itch.zone/html/20558925/index.html)).

## 4. Framing

[suji_pop's 2026-11-17 post](https://x.com/suji_pop/status/2122685661077725332) treats unconventional framing as a way to carry emotion in a short anime-style clip. The devices named there:

- A crop that does not show the whole face.
- The figure tucked into a corner, with a lot of empty space around them.
- The figure pushed to the very edge of the frame.

Those are additions to, not replacements for, the project's usual full-body card and portrait framings. A combat card still wants a readable body and weapon; a scene clip can afford a tighter or more off-centre shot, especially once the character is already known from the still.

Write the framing into the template in concrete terms (where the figure sits in the frame, how close the crop is, what the empty space is doing) rather than only naming an emotion.

## 5. Locking a style

The post that clip quotes, [suji_pop on 2026-11-16](https://x.com/suji_pop/status/2122335429072757081), lists the knobs used to lock an anime look the author wanted:

- Hand-drawn outlines.
- Simpler character design.
- Depth of field.
- Removing the rim-light prompt (a light the author no longer wanted).
- Colour grading afterwards in CapCut, described there as cinematic blue plus luminance.

The transferable idea is to change one control at a time, keep a short written style lock, and do a grade after the generate rather than asking the model to finish the look. For this project, the style lock already lives in the art bible and in the stills prompt templates; carry those same terms into the clip prompt, and grade the accepted take rather than re-prompting for colour alone.

Rim light is a project-by-project choice. The lesson is "drop a prompt that is fighting the look," not "never use rim light."

## 6. Tools (leads, not locks)

No tool is locked for this project yet. Public leads:

| Use | Reported tool | Source | Notes |
| --- | --- | --- | --- |
| In-game cinematics | Higgsfield | [Astra AI disclosure](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse) | Method and clip lengths not published on the public page. A jam comment said the cutscenes still "feel" generated; four days was the studio's stated limit on polish. |
| Video batches | Higgsfield Seedance 2.5; MiniMax H3 and H3 Max | [A, how we made it](https://html-classic.itch.zone/html/20558925/index.html) | 86 video outputs were recorded in that team's ledger. Settings, durations, and image-to-video versus text-to-video are not in the summary page. |
| Post grade | CapCut | [suji_pop](https://x.com/suji_pop/status/2122335429072757081) | Used after the generate, for a colour pass. |

Pick a tool in a later approved decision. Until then, record the actual service, model id, and whether the take was image-to-video or text-to-video in the clip's provenance, the same way stills are logged.

## 7. Review loop

Follow the stills loop, with a few clip-specific checks.

1. Draft a template with a locked still as the reference, a target length, a framing note, and the motion you want. Wait for approval before generating.
2. Generate a small batch, not a long reel. Show every take. Describe what is actually on screen, including failures (identity drift, extra limbs, a mask or hook that changed, clothing that slipped a tier, a camera move that was not asked for).
3. Check the take against the locked still: face, body, costume, palette, and any unique props. Check the framing against the template. Check that the motion is short and readable.
4. Grade or cut only after a take is close enough to keep. A colour pass will not restore a lost likeness.
5. Lock only with the owner's approval. A thumbs-up, "okok", "lets do it", or "continue" on a drafted plan is already treated as approval on this project; say so when you take it that way.
6. Keep the still and the clip together in the concept folder once both are locked, and record the model, prompt, source still, and date.

Play the clip as the player will see it, not only in the generator's preview. Cut the Reality's short log is about presentation in motion: a stand-up-to-walk had to be playtested until it read as one movement, and a sequence was too bright for its spotlights to be readable ([Cut the Reality](https://ayayca.itch.io/cut-the-reality/devlog/1779979/cut-the-reality-glass-box-devlog)).

## 8. Lessons learned

Add new rows at the top when a clip round teaches something. The rows below are from public sources, written so they can be reused here.

| Date | Lesson | Source |
| --- | --- | --- |
| 2026-11-18 | Short clips (around half a minute in the study videos) are a workable unit; do not start with long-form video. | [suji_pop, 2026-11-17](https://x.com/suji_pop/status/2122685661077725332), [suji_pop, 2026-11-16](https://x.com/suji_pop/status/2122335429072757081) |
| 2026-11-18 | Start from locked key art and keep the character's stills language in the clip prompt. Name only what is worn or held if a model invents a default look. | Project stills pipeline; [A, how we made it](https://html-classic.itch.zone/html/20558925/index.html) |
| 2026-11-18 | Unconventional framing (face crop, corner placement, edge of frame, empty space) can carry emotion in a short clip. Write it into the template. | [suji_pop, 2026-11-17](https://x.com/suji_pop/status/2122685661077725332) |
| 2026-11-18 | Lock style with a short written list (outline, simple design, depth of field, which lights to drop) and grade after the generate. | [suji_pop, 2026-11-16](https://x.com/suji_pop/status/2122335429072757081) |
| 2026-11-18 | A small number of presented scenes is enough for a slice (Astra: three cinematics in a four-battle prologue). Higgsfield is a reported cinematic tool, not yet a project lock. Public comments can still read those clips as generated if polish is thin. | [Astra](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse), [rate page comment](https://itch.io/jam/2026-epic-ai-megajam/rate/5375705) |
| 2026-11-18 | Motion has to be playtested for readability, not only accepted from a preview window. | [Cut the Reality](https://ayayca.itch.io/cut-the-reality/devlog/1779979/cut-the-reality-glass-box-devlog) |

## 9. Sources

- [suji_pop, 2026-11-17, post 2122685661077725332](https://x.com/suji_pop/status/2122685661077725332)
- [suji_pop, 2026-11-16, post 2122335429072757081](https://x.com/suji_pop/status/2122335429072757081)
- [ASTRA: The Twelve of the Eclipse](https://blackrosestudiosbr.itch.io/astra-the-twelve-of-the-eclipse). The page says a full development log is linked on the jam submission; that log was not reachable from the public rate page on 2026-11-18 (see the [AI Game Development Guide](../ai_game_development_guide.md) §9).
- [A: how we made it](https://html-classic.itch.zone/html/20558925/index.html)
- [Cut the Reality Glass Box](https://ayayca.itch.io/cut-the-reality/devlog/1779979/cut-the-reality-glass-box-devlog)
- [2026 Epic AI MegaJam](https://itch.io/jam/2026-epic-ai-megajam)

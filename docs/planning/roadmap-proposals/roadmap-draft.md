# Roadmap draft: short animations and game assets

> **Superseded 2026-11-21.** The owner adopted the video and assets roadmap. The living document is [`docs/planning/video-assets-roadmap.md`](../video-assets-roadmap.md) (lead: cursor / Rogue Play). Claude files GitHub issues from that file, not from this draft. The text below is the draft as written, kept for history.


Draft for the owner, written from the seven proposals in this folder (cursor, gemini, grok, kimi, mistral, codex, claude). **Not adopted.** No GitHub issues are created until the owner decides the questions in §5. Everything here was checked on `main` on 2026-11-21 unless marked "claim to check".

## 1. Where the proposals agree

1. **Stills into the game come first.** All seven put a first locked sprite in Godot (`#105`) and the card, background and icon sizes (`#39`, `#104`, `#101`) ahead of any clip volume. It needs no new weight, it is the cheapest real test of the art in the engine, and it fixes the import path that clips and rigs reuse.
2. **No agent downloads or pins a video weight.** The owner names one local file (with its licence) or one hosted service before any take. The local lock has no video model (`models.lock.json` lists stills models only; two RTX 3090 Ti, about 24 GB each, 128 GB RAM). Capacity is not a benchmark: whether a given video model fits and how fast it runs is unmeasured.
3. **One pilot, not a batch.** One short clip from one locked still that passed review, one camera idea (guide §2), judged by the four-frame eye pass (start, about one third, about two thirds, end, with the stills checklist) and then watched at player size. The agent never locks a clip; the owner does. Stills `--max-drift 6` does not transfer: Grok's T73 shows an `ok` summary can hide a visibly wrong pose.
4. **Metrics are a fail-fast net, not the gate.** Sampled-frame drift, smear/recolour and frame-to-frame flicker (Kimi K1) run overnight and stay advisory until the pilot's numbers set the thresholds. CI stays GPU-free (dry-run and unit checks only); encodes run on the workstation.
5. **Reuse the stills machinery.** `regress.py` planning (`--seed`, per-seed table, skip-aware compare, `--dry-run`), `sheet_status.py` status words, the sheet schema habit. One manifest with a per-directory `manifest.json`, sha256, provenance and an `ai-register.csv` row per locked asset, and one roster tool (`asset_status.py`) for stills, clips and assets (Mistral A1, Kimi K3). A clip's tier is a link to its source still, not a new value.
6. **Rigged 2D is the likely default for characters; video is for a few presented moments.** Idles are not made with image-to-video (Grok). Godot's `Skeleton2D` is the first rig to try, Spine only if it cannot hold hair and cloth (Gemini); a manual Krita layer split of one character comes first and is the reference a decomposition model is later judged against.

## 2. New facts the proposals turned up

- **A clip already exists.** `game/art/ai-register.csv` rows 93-94 record VC16-2, `courtyard-aftermath-vial-pilot.mp4` and a Godot-playable `.ogv` copy (Seraphine and Sabine courtyard-aftermath, T1, `owner_approved_draft`, "not a shipping asset"), made by the Cursor video tool. Model, licence and seed are `unknown`. Codex checked with `ffprobe`: Theora/Vorbis, 480x640, 24 fps, 6.04 s, about 2 MB. So the question "which format does Godot play" has a first answer: Theora `.ogv` works for the existing clip; MP4 and WebM are still a claim to check for 4.7.2 (Claude C3).
- **Export packaging risk (Codex).** Both export presets in `game/export_presets.cfg` use `export_filter="all_resources"`, and `exclude_filter` does not list `art/concepts/*`. A concept still or the draft clip could ride into a build regardless of the manifest. Not verified against a built package; worth an audit before any shipping claim.
- **Texture filter (Claude).** `game/project.godot` sets `textures/canvas_textures/default_texture_filter=0` (nearest). Illustrated 1296x1728 art in a 1280x720 viewport will alias until this is decided; no per-node override was found.
- **The runtime manifest is placeholders only (Codex):** 43 entries (29 card art, 12 enemy art, 2 backgrounds), textures only, no clip or `SpriteFrames` kind and no `import_path`.
- **Hosted services may refuse T1/T2 content (Gemini); the local route handles any tier but needs a pinned weight.** That is a real constraint on the choice in question 2, and the tier decision stays with Kimi and Mistral.

## 3. Where they differ

| Topic | Positions | Draft resolution |
| --- | --- | --- |
| Video route | Gemini: local Wan 2.2 first-and-last-frame. Grok, Cursor, Mistral: owner names the route first, plain image-to-video before first-and-last-frame. Codex: no new video needed to start; use the existing clip. | Do the existing-clip playback first; the owner names the route (question 2) before any new take. |
| First pilot still | Grok: an expression still of a simple figure, few held props (not Thalassa's gun hand, Nyxara's claw, boss-2's prosthetic). Codex: the existing romance clip. | Play the existing clip as a packaging test; pick Grok's kind of still for the first new take. |
| Card aspect | Gemini: 3:4 now. Codex: compare 5:8 and 3:4 in the real card UI first. | Compare in the UI (question 4); decide, then crop. |
| Next motion step | Gemini, Claude: manual split and Skeleton2D idle. Codex: depends on need (idles vs scenes). | Rig pilot (`#103`, `#100`) after the first sprite is in. |
| Clip regress file | Cursor: `regress.py --kind clip`. Others: a separate sheet and tool. | One planner (`regress.py`), a clip sheet schema reviewed by Kimi and Mistral; compare the file the engine loads (Claude C6). |

## 4. Proposed phases (candidate issues)

Existing issues in brackets. Nothing below is created yet.

**Phase 0: decisions and audits, no GPU (about 1-2 days).** Texture filter policy; card aspect comparison in the card UI; Godot video-support check (Theora and MP4/WebM, 4.7.2); an export-package content audit (`all_resources`, `art/concepts/`); a manifest schema v2 draft (Mistral): `kind` clip and `sprite_frames`, `fps`, `loop`, `frames`, `duration_s`, `import_path`, `source`, sha256.

**Phase 1: art in the build (about 1-2 weeks).** First locked sprite into the fight scene, through the manifest (`#105`); card, background and icon sizes (`#39`, `#101`, `#104`); faction symbols and the world map as stills (`#94`, `#96`); manifest and `asset_status.py` with CI checks (hash, tier placement, ids unique, `res://` paths exist). The existing VC16-2 `.ogv` played in a simple viewer as a draft-status packaging test (`#98`).

**Phase 2: one new clip pilot (about 1 week, owner-gated).** Clip sheet schema and dry-run first; then one take on the route the owner names (`#99`), a four-frame eye report, the owner's verdict, and a measured report (attempts, GPU time, repair and review minutes, file size, outcome; zero yield reported as zero). Add K1 metrics to the same run to get their numbers.

**Phase 3: rigged idle (about 1-2 weeks).** Manual layer split of one character, `Skeleton2D` idle and expression face overlays (`#103`, `#100`); the owner chooses the approach from the result. The six locked expression faces as swappable overlays is Gemini's multiplier idea.

**Phase 4: scale or polish, only what phases 1-3 prove.** Background variants and combat flipbook effects (Gemini D, Codex A6), more characters on the chosen rig, more presented clips, the editors and MCPs the owner approves (`#102`).

**Deferred by consensus:** a multi-model video service, a second registry, whole-roster rigs, automated taste scoring, 3D character production, a pixel-art toolchain before `#104` is decided, and a broad MCP install programme.

**ComfyUI roster:** one more small sprint (14) to close the leftovers (below) while the roadmap is decided; none of it blocks the phases above.

## 5. Questions for the owner (one list, duplicates merged)

Each has my recommendation; answer by number.

1. **What does the next milestone show?** (a) one exported encounter with a cleaned sprite and the existing clip playing; (b) another video pilot first; (c) a rig first. *Recommend (a)* (Codex 1, Cursor 2).
2. **Video route for the first new take:** (a) you name one local file and licence, plain image-to-video first; (b) you name one hosted service for one pilot; (c) pin a first-and-last-frame model now. *Recommend (a); (b) is fine for one pilot* (Grok 2, Mistral 3, Cursor 1, Gemini 3). Note the tier constraint in §2 for (b).
3. **First still for the new take (`#99`):** (a) an expression still of a simple figure; (b) a combat card with a weapon; (c) a romance or allure still. *Recommend (a)* (Grok 1). If (c), the tier handling goes to Kimi and Mistral.
4. **Card shape:** (a) compare 5:8 and 3:4 in the real card UI, then choose; (b) keep 5:8; (c) 3:4 now. *Recommend (a)* (Codex 3, Gemini 1).
5. **Texture filter for illustrated art:** (a) project default to linear; (b) keep nearest and set linear per asset; (c) leave it. *Recommend (a)* (Claude 1).
6. **Rigs or clips for characters:** (a) rigs by default, a few video clips for presented moments; (b) clips for everything shown; (c) decide after both pilots. *Recommend (a)* (Claude 2).
7. **First rig target (`#100`):** (a) Godot `Skeleton2D`; (b) Spine (licence to ship); (c) Live2D frames. *Recommend (a)* (Gemini 2).
8. **Layer split for the first character (`#103`):** (a) manual in Krita while the decomposition weight's licence is verified; (b) wait for a pinned decomposition weight. *Recommend (a)* (Gemini 4).
9. **What counts as an eye pass on a clip:** (a) a metric row; (b) four-frame pass by an agent, then you watch it once at player size; (c) you watch every frame. *Recommend (b)* (Grok 3). **When do motion thresholds become gates:** (a) you name them now; (b) advisory until the pilot's numbers exist; (c) never. *Recommend (b)* (Kimi 1).
10. **Conventions:** (a) clips and assets reuse the stills conventions (kebab ids, per-directory manifest with sha256, provenance rows, models pinned in `models.lock.json` before first use) and one roster tool; (b) separate clip conventions. *Recommend (a)* (Mistral 1-2). **Clip prompts under the same deny-file guard as stills:** (a) yes; (b) no. *Recommend (a); implementation stays with Kimi and Mistral* (Kimi 2). **CI stays GPU-free after a video model is pinned:** *recommend yes* (Kimi 3).
11. **The existing courtyard clip VC16-2:** (a) private playback and packaging test, draft status kept; (b) prepare as a shipping candidate after provenance and review; (c) leave it. *Recommend (a)* (Codex 2). Its model, licence and seed are `unknown` in the register: can you fill them?
12. **Pixel-art icons (`#104`):** (a) illustrated cel-style only; (b) some pixel art. *Recommend (a)* (Gemini 5).
13. **First real sprite scene:** fight scene, main menu or card browser. *Recommend the fight scene* (Claude 4).
14. **May Claude check Godot's video support and test one encoded clip,** no new dependency? *Recommend yes* (Claude 3).
15. **Iteration budget for the first new motion trial:** (a) one small batch and one repair pass, then decide from the report; (b) open-ended; (c) tooling only. *Recommend (a)* (Codex 5).

## 6. After the answers

1. The owner answers §5; the lead updates this draft to a roadmap.
2. Issues are created from the phases, reusing `#97-#105`, `#39`, `#41`, `#94-#96` where they fit and adding new ones for Phase 0 and the manifest (labels `roadmap:art`, `roadmap:epic`), with an owner-go gate on every weight, service or install.
3. Each phase gets a bus sprint with the same rules as the ComfyUI sprints: path-scoped local commits, no push, the four filter files and anything that screens content stay with Kimi and Mistral.

## 7. ComfyUI leftovers (sprint 14 candidates)

`character-2` `left_hand_on_thigh` (hidden hand, no setting works: skip with a reason); `ember-retort-still` seed 2026111142 dial (avoided, not fixed); `character-3` eyes closed only on seed 23; the 0.6 `DESATURATED` ratio unchanged and unvalidated against a real fade; the full-roster final regress (Cursor T71) re-baseline; a clip-ready `regress.py` refactor only after Phase 2's schema is approved.

# Art Bible: Project Rogue Play

*Art direction, artist practice guidelines, and AI reference protocols for Project Rogue Play, derived from [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md) §7.*

---

## 1. Aesthetic Direction

**Project Rogue Play** uses an **anime style** aesthetic featuring expressive character illustration, readable combat stances, and clean UI framing tailored for desktop deckbuilder gameplay.

### Core Visual Principles
- **Clarity in Combat:** Card frames must display both stance faces clearly without requiring mouse hover.
- **Expressive Character States:** Visual cues reflect character composure, combat stance, and Allure threshold shifts.
- **Adult-by-Design Standards:** All characters are designed unequivocally as adults. No school uniforms, juvenile tropes, or ambiguous age markers.

---

## 2. Artist Practice Pipeline

The solo art pipeline is built on deliberate daily practice (≈ 1 hour/day, ~7 hours/week) using physical and digital media (Krita + pen tablet):

- **Weeks 1–16:** Drawabox Lessons 0–2 plus the 250-box challenge. Practice the 50% rule (equal time on fundamentals and free creative drawing). Digital warm-ups and gesture sketches in Krita.
- **Weeks 17–34:** Drawabox Lessons 3–5 (organic forms), followed by Proko figure drawing (gesture, mannequinization, proportion). Digital gesture sessions.
- **Weeks 35–60:** Proko anatomy and anime style illustration (heads, eyes, hair, costume design, character turnarounds).

---

## 3. AI Concept References Protocol

AI image generation is used strictly for **concept references** during early prototyping. AI images never ship directly as production assets in month one.

### 3.1 Allowed Reference Models
Every model version, file hash, and license must be logged in `game/art/ai-register.csv`:

| Model | License | Notes |
| --- | --- | --- |
| Illustrious XL v2.0 | Permissive commercial license | Allowed for concept references. |
| Animagine XL 4.0 | CreativeML OpenRAIL++-M | Allowed. Commercial use permitted with use-based restrictions. |
| SDXL base 1.0 | CreativeML OpenRAIL++-M | Allowed for concept generation. |
| FLUX.1 [schnell] | Apache-2.0 | Allowed. |
| Qwen-Image | Apache-2.0 releases | Allowed. Check individual release cards. |

*Excluded for commercial restrictions:* NoobAI-XL and FLUX.2 [dev].

### 3.2 "Draw First, AI Second" Workflow
- Human line art and thumbnail composition always precede reference lookups.
- AI never draws what the artist is learning to draw.
- Maintain layered project files (Krita `.kra`) to establish clear provenance.
- Comply fully with Valve's Steam Content Survey disclosure policies regarding AI assistance.

### 3.3 Prompt and Style Protocol (prototype pipeline)
- The generation pipeline lives in `game/tools/art/comfyui/` (see `docs/design/art_pipeline_v0.md`); prompts are data files, one per asset, with a shared style block prepended to every positive prompt and a shared negative block appended to every negative prompt.
- The style block fixes the anime direction, the RP-7A palette roles, clean line art, and "no text, no border, no watermark". Cards ship full-bleed; the UI frame adds borders.
- **LoRAs (owner decision 2026-10-14):** anime LoRAs, including ones trained on adult NSFW art, are allowed. A LoRA must be pinned in `models.lock.json` with source and hash, and must pass the training-tag screen (no minors or minor-coded tags; deny list in the lock). If its licence is unknown, every asset it produced carries `production_blocker` in the manifest and stays a placeholder until a licence is found or the asset is removed.
- All prototype assets are tier **T0**: the negative block excludes nudity and sexual content, and every character prompt states adult characters.
- Every AI asset records model, licence, source, and seed/prompt reference in `game/data/assets/manifest.json`; the machine-readable pins are `models.lock.json`.

### 3.4 Conversation concepts and locked references
Owner-locked images from Cursor GenerateImage, or another conversation image tool, are concept references. They are not ComfyUI or Illustrious pipeline renders. Store the file under `game/art/concepts/` and log it in `game/art/ai-register.csv` with the tool name, and with `unknown` wherever the tool did not return a model id, licence, or seed. Do not append those files to `game/tools/art/comfyui/provenance.jsonl`. Do not copy them onto T0 placeholders under `game/assets/`, and do not rewrite a pipeline prompt's `positive` text so the recipe claims to have produced them. A prompt `locked_reference` field or a manifest note may point at the file; `run_batch.py` does not read `locked_reference`. Figures stay adult: no school uniforms and no juvenile tropes. The locked card concepts on file are Strike, Tempt, Block, Tease, Energy, Draw, Advance, Weave Guard, Weave Strike, Afterglow, Escalate, Break Point, Focus, Hold Back, Soften, Mutual Gaze, Pressure, Weak, Recover, and Withdraw (`game/art/concepts/cards/strike-locked.jpg`, `tempt-locked.jpg`, `block-locked.jpg`, `tease-locked.jpg`, `energy-locked.jpg`, `draw-locked.jpg`, `advance-locked.jpg`, `weave_guard-locked.jpg`, `weave_strike-locked.jpg`, `afterglow-locked.jpg`, `escalate-locked.jpg`, `break_point-locked.jpg`, `focus-locked.jpg`, `hold_back-locked.jpg`, `soften-locked.jpg`, `mutual_gaze-locked.jpg`, `pressure-locked.jpg`, `weak-locked.jpg`, `recover-locked.jpg`, and `withdraw-locked.jpg`).---

## 4. Content Tiers & Depot Separation

Assets must be tagged in manifests by content tier:
- **T0 (Clean):** Universal UI, cards, and SFW character art.
- **T1 (Suggestive):** M-rated base game assets (suggestive poses, romance-coded scenes).
- **T2 (Explicit):** Explicit illustrations and uncensored scenes reserved strictly for the Steam Adults-Only DLC depot.

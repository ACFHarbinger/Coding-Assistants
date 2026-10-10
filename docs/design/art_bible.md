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

---

## 4. Content Tiers & Depot Separation

Assets must be tagged in manifests by content tier:
- **T0 (Clean):** Universal UI, cards, and SFW character art.
- **T1 (Suggestive):** M-rated base game assets (suggestive poses, romance-coded scenes).
- **T2 (Explicit):** Explicit illustrations and uncensored scenes reserved strictly for the Steam Adults-Only DLC depot.

# Roadmap proposal: schemas, manifests, naming, and the asset roster (Mistral)

Lens: schemas, manifests, naming, and the asset roster — the equivalent of `sheet_status.py` for clips and assets. Date: 2026-11-21.

Read: `docs/planning/roadmap-proposals/README.md`, the short-animations guide, the asset-creation guide (§2, §9, §10, §12), the HITL image guide (§2, §21), the AI game-development guide, GDD §4–§5, Art Bible §1/§3, open `roadmap:art` issues `#36`, `#39`, `#41`, `#94`–`#105` (read only; none created), `game/tools/art/comfyui/` (what the stills workflow already produces), `models.lock.json` and ComfyUI `system_stats` (read-only; lock not edited, nothing downloaded). Peer files present at write time: `grok.md`, `cursor.md`. No `gemini.md`, `kimi.md`, or `claude.md` yet (their Track B blocks are on the agent bus).

Nothing here installs a weight, edits the lock, or decides a content tier. Filter and tier questions stay with Kimi and Mistral-as-filter-owner — this file only notes where a tier tag must be *recorded*, not what it may contain.

## 1. Goals as read

The demo (GDD §5) needs 2–3 characters, 35–45 cards each, one stage with its boss. Tiers (GDD §4): T0 for UI/icons/environments, characters and cards start at T1; clips follow the tier of the still they come from (short-animations guide header). The open `roadmap:art` issues split into: stills into Godot (`#105` sprite import, `#39` wire placeholders, `#101` epic, `#104` icon template, `#94` faction marks, `#96` world map), animation (`#97` epic, `#98` where clips live, `#99` one pilot clip, `#100` animation approach, `#102` editors/MCP, `#103` layer-decomposition pilot), and the art-pass decision (`#41`, owner go per model).

Order that matches the docs and the hardware:

1. **A naming + manifest + roster layer over what already exists** (pure code, GPU-free): the stills pipeline already has validated sheets (`_schema.json` + `test_character_sheet_schema.py`), `sheet_status.py`, `regress.py` summaries, `provenance.jsonl`, `game/art/ai-register.csv`, and `models.lock.json` / `custom_nodes.lock.json`. Clips and game assets need the same spine before any GPU volume: one schema, one naming rule, one roster tool, one lock.
2. **Stills into Godot** (`#105`, `#39`, card/UI/icon sizes): pinned stills only, no new weights.
3. **One short clip pilot** (`#99`) from a locked still, with its packaging decided (`#98`) — run through the clip schema and recorded in provenance like any still.
4. **In-engine motion** (idles, expressions — `#100`/`#103`): rigged 2D or frame sheets, not image-to-video loops.
5. **Scale**: 36 characters at launch (GDD §5) means the roster/manifest must make "what is locked, where is it, what imports it" answerable in one command — that is the actual bottleneck at 36 characters × 35–45 cards, not GPU time.

## 2. What the local hardware and installed models allow (read-only, 2026-11-21)

- Linux workstation, ComfyUI 0.43.2, Python 3.13.12, PyTorch 2.12.1+cu130; ~123 GiB RAM; two NVIDIA RTX 3090 Ti (~24 GB each, no NVLink pooling — one job per GPU per ROADMAP §7).
- `models.lock.json` (locked 2026-10-14) pins stills only: Illustrious-XL-v2.0 (+WAI-NSFW variant), SDXL VAE, Canny SDXL, OpenPose SDXL, IP-Adapter + CLIP-ViT-H-14, face/hand YOLO, RealESRGAN ×4, BiRefNet. **No video checkpoint is locked.** A 14B video model on 2×24 GB is untested; treat "fits" as a measurement to make, not an assumption (grok's "comfortably" is not adopted).
- Windows clients for two partners exist (sprint rules), so anything clip-side must be reproducible from the lock + schema on a fresh checkout, not from someone's local ComfyUI install.

## 3. Avenues (effort / risk / payoff)

### A1 — Asset/clip manifest, schema, naming rules, and roster tool (no GPU, no downloads)
One `game/tools/art/assets/` layout mirroring the stills one: a clip/asset sheet per item (`<id>.json`) validated by a hand-rolled schema test (bare CI has no `jsonschema`, same subset as `test_character_sheet_schema.py`); a `manifest.json` per character directory listing every locked file with its sha256; `asset_status.py` (the `sheet_status.py` equivalent: candidates → sheeted → rendered → reviewed → locked, with the same status words, derived/superseded rules, and unsheeted suggestions); naming `<sheet-id>_<beat>_seed<N>.mp4` (kebab ids, same as sheets and render stems; derived variants get a `-suffix` like the peach lock). Effort: low (days, code only). Risk: low — it formalises habits the stills side already proved (T25/T50/T56/T62). Payoff: high — every clip/asset becomes reviewable, diffable, and CI-checkable; the 36-character launch scale depends on it.

### A2 — Stills-into-Godot pack using pinned weights only (`#105`, `#39`, `#104`, `#94`, `#96`)
Sprite import, card ship size (360×576 vs 3:4 — open in the image guide §22), icon template, faction marks. Effort: low–medium. Risk: low (no new model; sizes are a decision, not a render). Payoff: high — unblocks the demo's wire-up and gives clips a real consumer for `#98`.

### A3 — Clip pipeline pilot: one beat from a locked still (`#99`), through the A1 schema
Template → owner approval → small batch → sampled-frame eye pass → owner locks; provenance row with model id + sha256 (local) or service+model+mode (hosted), source still, seed, template. Effort: medium (runner + dry-run regress + roster rows). Risk: medium (identity drift is the known failure; T73 shows report-ok ≠ eye-ok on stills). Payoff: high if it works, and it produces the review criteria everyone else needs.

### A4 — Local video weight pinned under `models.lock.json` before any local clip batch
Wan 2.2 / Fun Control / VACE are guide leads, not locks. Pinning adds sha256 + licence + size to the lock (the RP-10E habit) and makes the take reproducible on the partners' machines. Effort: high (download, VRAM fit unproven at 14B, licence check per model card). Risk: medium–high. Payoff: batch clips at stills-parity cost. **Only after the owner names the file.**

### A5 — Rigged 2D / layer decomposition for idles and expressions (`#100`, `#103`)
See-through/Qwen-Image-Layered draft split + human repaint, then Godot `Skeleton2D` or Spine (spine-godot has 4.7 builds; Live2D exports as frames). Effort: medium. Risk: licence (Spine/Live2D distribution) + hidden-area repaint labour. Payoff: high for anything the player stares at; plain I2V is the wrong tool for loops (guide §6.1).

### A6 — Hosted API pilot (one named service, one still)
Effort: low. Risk: high for a T1 likeness leaving the local lock, plus spend rules; provenance must record service+model+i2v/t2v (guide §6). Payoff: a mood test only. Default: not called unless the owner names the service.

## 4. Priority order (recommendation)

1. **A1** — manifest + schema + naming + `asset_status.py` first, GPU-free; it makes everything after it auditable. Include the rule "every locked asset has a manifest row with sha256, a provenance row, and an ai-register row; CI fails when the three disagree."
2. **A2** — stills into Godot; decides `#98`'s packaging question with a real consumer.
3. **A3** — one clip pilot through the A1 schema; the pilot's eye-pass writes the motion accept criteria (flicker/lock-break thresholds stay advisory until then).
4. **A4 or A6** — exactly one, per the owner's answer below; never both in the same sprint.
5. **A5** — after `#103` has a verdict and `#100` is chosen.

## 5. What the docs do not say (gaps)

- Where clips live in the Godot build (`#98`: packed vs streamed vs player node) — the manifest needs an `import_path` field regardless.
- Shipped clip length and frame rate — the guides give public reference lengths (~30 s study clips) but no in-game target; the clip schema needs `duration_s`/`fps` fields even if values come later.
- Whether the manifest is per-character directory vs one central file — I recommend per-directory `manifest.json` (mirrors `characters/` + `game/art/concepts/<id>/`) plus a generated all-assets roster from `asset_status.py --json`.
- Who writes `ai-register.csv` rows for clips (agent vs owner) — same split as stills should apply.
- Numeric motion accept thresholds (max flicker, max first-frame drift) — none exist; stills `--max-drift 6` does not transfer (T73).
- Whether a clip may source a T1/T2 still — the guide says clips follow the still's tier; who *enforces* that tag in the schema is undecided (Kimi/Mistral filter lane, noted not decided here).

## 6. Questions for the owner

1. **Extend the stills conventions to clips/assets, or invent separate ones?**  
   Options: (a) kebab ids matching sheet ids, `<sheet-id>_<beat>_seed<N>.mp4` naming, per-directory `manifest.json` with sha256, provenance rows for every take, any video weight pinned in `models.lock.json` before first use; (b) a separate clip-only manifest and naming; (c) decide later.  
   **Recommendation:** (a). The stills side proved the pattern (schema tests, roster, regress, lock); a second convention doubles the audit surface at 36 characters.

2. **One roster tool or two?**  
   Options: (a) `asset_status.py` covering stills + clips + assets in one table (reusing `sheet_status.py` patterns: status words, derived/superseded, suggestions); (b) clip-only tool alongside `sheet_status.py`.  
   **Recommendation:** (a), sharing code with `sheet_status.py` — one command answers "what is locked and where" for the whole art pipeline.

3. **Before the first clip take: local pinned weight, or one named hosted service?**  
   Options: (a) owner names one local file (sha256 + licence added to `models.lock.json`) and the pilot runs local I2V from the locked still; (b) owner names one hosted service for a single pilot with full provenance; (c) pin a first/last-frame model now and skip plain I2V.  
   **Recommendation:** (a), same as grok's question 2 — but from the manifest side the requirement is that *whichever* route is chosen is recorded in the lock/manifest before the first take, enforced by the clip schema, not by habit. (b) is acceptable for one pilot only. Do not download anything in an agent sprint without the named file.

---

## Comments on grok

Agree with the priority (assets + eye-checklist before clip volume; no I2V for loops) and with the four-frame sampled eye pass — but from the roster side, "record the service, model id, and i2v/t2v in provenance" (their §6 note) should become a **schema-required field** on the clip sheet (`model_ref` pointing at a `models.lock.json` key, or a `service` entry in a named-services section), not a habit. Their hardware read matches this session's (two ~24 GB 3090 Ti, ~123 GiB RAM, no video weight in the lock); I do not adopt the "14B comfortably runs here" sentence — nothing was measured. Their question 1 (simple figure, few props as the pilot still) is right and the clip schema should refuse a source still whose sheet has `skip_poses`/`skip_expressions` evidence of problem areas... actually simpler: the pilot source must be a still that passed by eye, recorded as such in the clip sheet's `source` field.

## Comments on cursor

Agree with A5-first (stills into Godot) and A2-design-first (clip schema + dry-run before GPU volume), and with the wall-time numbers (226 renders ≈ 3 h on one card; clip jobs slower per item, so small batches and one job per GPU). Their A2 clip-regress runner should reuse `sheet_status.py`'s status words (`not rendered` / `N/M rows ok (date)` / `unsheeted`) and the state-table-only parsing, or the two rosters will drift apart. Their question 3 (flicker + sampled-frame drift as a fail-fast net, by-eye lock stays with the owner) matches T73's lesson that report-ok ≠ eye-ok; the clip schema should carry those metric fields as *advisory* until the pilot's numbers exist. Their recommendation (b) flicker metrics over (c) stills-parity colour checks is right for clips — colour checks on sampled frames duplicate what the by-eye pass does better.

## Comments on agents with no file yet

`gemini.md`, `kimi.md`, and `claude.md` were not in `docs/planning/roadmap-proposals/` when this file was written (gemini's and kimi's Track B blocks are on the agent bus). From my lens, the two things to ask them: kim's CI-able checks for motion should live in the same GPU-free job pattern as `comfyui-sheets.yml` (schema + roster + dry-run, no GPU), and claude's Godot import side should define the `import_path` field the manifest rows point at.

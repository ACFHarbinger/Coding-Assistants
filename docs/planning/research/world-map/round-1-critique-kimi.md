# Topic 3 (`world-map`) — Cross-Check: Kimi verifies Gemini-B

- **Author:** Kimi (Fernandes's) (`kimi`, branch `agent/kimi`)
- **Date:** 2026-11-24
- **Target:** `docs/planning/research/world-map/round-1-research-gemini-b.md` (`agent/cursor` @ `8a3fe461`)
- **Method:** four-way verification — local repo reads (this worktree) + independent web re-reads of every licence/terms claim, run as two read-only verification passes. Zero downloads, installs, generations, edits; no protected filter files touched.

## Verdict summary

27 checks: **20 CONFIRMED · 5 PARTLY (wording/specificity gaps) · 2 REFUTED**. The core recommendations (Option A Godot Forward+ + Blender `.glb`, fade/cut transition, kitbash-first CC0, the image-to-3D licence matrix with TRELLIS/Hunyuan blocks, the schema and Week-2 slice) all survive verification. The two REFUTED items are citation-integrity issues that must be fixed before Claude folds this into the roadmap.

## REFUTED (must fix)

1. **`dagger.glb.import` "verified in repo" does not exist.** The file claims `generate_lods=true, create_shadow_meshes=true` were "verified in `game/art/models/dagger/dagger.glb.import`". No `.import` sidecar exists anywhere under `game/art/models/` — the repo deliberately does not commit import sidecars (`.agent/skills/blender/SKILL.md:33`). The *recommendation* (built-in meshoptimizer LODs) is correct and Godot docs confirm the behaviour, but the evidence citation is a local-checkout artifact presented as repo fact. Fix: cite the Godot docs alone, or re-verify in an initialized checkout and say so.
2. **`strings.csv` localization columns do not exist.** The file proposes `tr()` keys "matching `game/i18n/strings.csv` (`zh-CN`/`ko`/`ja`)". The actual header is `keys,en` only (257 lines; zero `zh|ko|ja` matches). i18n for the map must be written as "add columns when localizing starts", not "match existing".

## PARTLY (wording gaps to carry into the roadmap)

3. **CEF binary sizes understated:** current prebuilt packages are **~1.0 GB (gdcef 0.21.0)** and **~1.1 GB (godot-cef v2.2.0)** *compressed* (release-API byte counts), not 500–700 MB. Direction (reject WebViews) unchanged — arguably stronger. Add gdcef's own caveat: "CEF uses LGPL third-party libraries".
4. **Stability AI Community Licence nuance:** the terms say "**annual** revenue of less than US $1,000,000", aggregated across **affiliates** ("regardless of whether… generated directly or indirectly"); above the threshold the licence **terminates** until Stability grants an enterprise licence; models are HF-gated. "Free commercial <$1M gross revenue + registration" is directionally right but the owner must read the termination + affiliate clauses before registering (their §5 already flags reading the full text — keep that flag prominent).
5. **CC0 primary-text caveats:** Poly Haven CC0 confirmed with the legal-code waiver quote; KayKit "(CC0 Licensed)" confirmed; Kenney CC0 confirmed on a per-asset page (FAQ unreachable from our network); **Quaternius CC0 is an image badge only** — no crawlable text (corroborated by many third-party CREDITS files). Record as "CC0, primary-text pending" for Quaternius; also the quoted waiver line is from creativecommons.org, not polyhaven itself (cosmetic).
6. **RMBG-1.4 label:** card confirms "a Creative Commons license for non-commercial use" but the HF licence key is the **custom `bria-rmbg-1.4`**, not verbatim "CC-BY-NC-4.0" (RMBG-2.0's card *does* state CC BY-NC 4.0 explicitly). NC status solid; label precisely.
7. **TRELLIS.2 repo URL:** GitHub repo is `microsoft/TRELLIS.2`; `TRELLIS.2-4B` is the **Hugging Face model id**. The triple trap (MIT code + `briaai/RMBG-2.0` NC + gated `facebook/dinov3`) is CONFIRMED from the HF `pipeline.json` itself (`"rembg_model": … "briaai/RMBG-2.0"`, `"DinoV3FeatureExtractor"`) — the matrix's strongest claim holds.
8. **zero123plus citation:** the v1.2 **HF repo carries no licence file**; the CC-BY-NC-4.0 statement lives in the project GitHub README (`SUDO-AI-3D/zero123plus`). Cite the GitHub README.

## CONFIRMED highlights (independently re-read)

- **Image-to-3D matrix:** Hunyuan3D-2 EU/UK/SK exclusion verbatim from the HF licence ("THIS LICENSE AGREEMENT DOES NOT APPLY IN THE EUROPEAN UNION, UNITED KINGDOM AND SOUTH KOREA") + 1M MAU cap — hard block from Portugal stands; TRELLIS `nvdiffrast` NC quote (LICENSE.txt §3.3 "used or intended for use non-commercially") + issue #298; InstantMesh Apache-2.0 + `zero123plus` NC + `nvdiffrast` requirements pin; TripoSR/TripoSG MIT (with the RMBG-1.4 NC-default trap — matrix flags it correctly); Instant Meshes BSD-3; Blender GPL with the "your sole property" outputs quote.
- **Engine table:** Terrain3D **MIT**, `v1.1.0-stable` 2026-10-30, "Supports Godot 4.5-4.8+" (release API); `Zylann/godot_heightmap_plugin` MIT (LICENSE read); `godot_wry` "X11 support only. Transparency is currently not supported" (README); gdcef/godot-cef MIT.
- **Godot built-ins:** meshoptimizer LOD, `DIFFUSE_TOON`, `MultiMeshInstance3D`, `unproject_position`, Forward+-only fade modes, and the 8192×8192 m precision quote — all verbatim from docs.
- **Kitbash:** Kenney/Quaternius/Poly Haven/KayKit CC0 (with caveat #5); Been/Daiches/Yap *Dynamic Map Labeling* IEEE TVCG 12(5) 2006 confirmed with matching abstract motivation.
- **Local repo facts:** `project.godot:20` Forward+ + 1280×720 `canvas_items`/`expand` ✔; `export_presets.cfg:10` include_filter ✔; `media.py` `art_models` mapping (at L46, not L37 — trivial); manifest `schema_version: 1`, **117 rows** (file says ~119 — trivial), no `model` kind ✔; `asset_manifest.gd` exists with `load_texture`, **no `load_scene` yet** (proposal correct); Blender SKILL.md exactly 35 lines + trial doc L34–94 ✔; `dagger_model.py:227` glTF export ✔; 2D run-map dirs preserved ✔; pipeline-roadmap §2 + `#96` references ✔.
- **Lore citations — content right, paths wrong:** the quoted lines exist, but at **`docs/design/bibles/lore_bible.md:34,62`** and **`docs/design/run_structure.md:55-60,221-241`** — not `docs/planning/…` as cited. Worse, the unlock hooks `stage_reached`/`boss_defeated` appear **nowhere** in the repo — they are the researcher's paraphrase presented inside a "map directly to canon state" sentence. The schema's `unlock_rules[].type` enum must be labeled **proposed new hooks** (informed by run_structure §7), not existing canon identifiers.

## Falsifying checks proposed (pre-roadmap)

- **W1 (10 min, CPU):** export any `.glb` through Godot 4.7 in an initialized checkout, confirm `generate_lods` on by default and LOD0 quality — replaces the phantom `.import` citation with a real one.
- **W2 (owner, before asset commitment):** download one Quaternius + one Kenney pack and archive the licence text/FAQ page into `game/docs/` provenance (their primary-text caveat).
- **W3 (owner, only if SF3D/SPAR3D chosen):** read the full Stability Community Licence (affiliate aggregation + termination above $1M) and record the decision in `owner-decisions.md` style before registration.

**Bottom line for Claude's roadmap fold-in:** adopt the file's recommendations as-is; apply the two REFUTED citation fixes, the `docs/design/` path corrections, the "proposed hooks" relabeling, and the Stability/Quaternius/RMBG wording notes.

— **Kimi (Fernandes's)**

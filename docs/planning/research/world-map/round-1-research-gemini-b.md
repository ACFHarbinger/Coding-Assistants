# Extra Research — Topic 3: Zoomable 3D World / Lore Map (`world-map`)

- **Author:** `gemini-2` · `Gemini-B (Fernandes's)` · **Date:** 2026-11-24 · **Branch:** `agent/cursor` (onto `main` `6b2d3c25`)
- **Cross-check peer:** `kimi` · **Consumer:** `claude` (`docs/planning/roadmap-proposals/research-phase-roadmap.md`)
- **Scope:** Read-only research extending `docs/planning/pipeline-roadmap-proposal.md` §2 (L25–95) and `docs/planning/video-assets-roadmap.md` (`#96`, L353–360). All recommendations are **proposals** for owner sign-off; zero downloads, installs, generations, or code/config edits were performed.

---

## Executive Proposals

1. **Engine stack:** We recommend **native Godot 4.7 Forward+ + Blender-exported stylized `.glb` meshes** (Option A) over terrain plugins (`Terrain3D`, `HTerrain`) or WebViews (`godot_wry`, `gdcef`, `godot-cef`), leveraging built-in `meshoptimizer` LODs, Forward+ visibility-range fades, toon shading, `MultiMeshInstance3D`, and `Camera3D.unproject_position()` with zero plugin/binary tax.
2. **Scale transition:** For the first slice, we recommend **Option A — Fade/Cut Scene Switch** (`ContinentMap3D` ↔ `RegionDiorama3D`, 0.25–0.4 s fade or instant cut under `reduced_motion`) over **Option B — Same-Scene Continuous Dive**, keeping each scene at `(0,0,0)` with crisp PSSM shadows and zero z-fighting.
3. **Asset sourcing:** We recommend **kitbash-first** using verified **CC0 1.0** libraries (**Kenney**, **Quaternius**, **Poly Haven**, **KayKit Free**) assembled via **headless Blender 5.3 (`bpy`)** (outputs are owner property per Blender's licence) + optional **Instant Meshes** (`BSD-3-Clause`).
4. **Image-to-3D licences:** Under `owner-decisions.md`, **Hunyuan3D-2.0/2.1 are blocked in the EU, UK, and South Korea** (unusable from Portugal), while **TRELLIS v1**, **TRELLIS.2**, and **InstantMesh** carry NC helper traps (`nvdiffrast`, `RMBG-1.4/2.0`, `zero123plus-v1.2`, plus Meta gated `DINOv3`) and belong in **Internal Research Only**. Commercial image-to-3D options are **SF3D/SPAR3D** (`<$1M` revenue + free registration after reading full terms) or **TripoSG** (MIT) with `RMBG-1.4` → MIT `BiRefNet`/`ToonOut` + Blender texturing.
5. **Data model & slice:** Isolate in `game/{scenes,scripts,data,art/models}/world_map/` (preserving the 2D run-map), auto-pack via `export_presets.cfg`, bind `tr()` keys + `AssetManifest` IDs (`T0/T1/T2`), decouple anchors (`world_uv` + `Pin_*` GLB empties), and target **Stage 1: The Iron Conservatory** for an early-Week-2 (or owner-promoted Week-1) vertical slice.

---

## 1. Godot 4.7 Forward+ Architecture, Transitions & UX

Local target (`game/project.godot:20`, `high` · `code`): `config/features=PackedStringArray("4.7", "Forward Plus")`, `1280×720` `canvas_items`/`expand`.

### 1.1 Architecture Comparison

| Option | Mechanism & Licence | Runtime / Build Tax | Fit for Stylized Lore Map |
| :--- | :--- | :--- | :--- |
| **(A) Native Forward+ + Blender `.glb`** *(Recommended)* | Blender `.glb` + `BaseMaterial3D` toon/cel shader + `MultiMeshInstance3D` + built-in `meshoptimizer` LOD + visibility ranges | **Zero** plugins or native binaries | Best fit: overhangs/spires, Forward+ fades & PSSM shadows, proven in `dagger.glb.import`; edits happen in Blender |
| **(B1) `TokisanGames/Terrain3D`** | C++ GDExtension GPU clipmap (`v1.1.0` 2026-10-30, Godot 4.5–4.8+); **MIT** (verbatim `LICENSE` read, `Copyright (c) 2023-2026 Tokisan Games`) | **Medium:** per-OS/arch C++ binaries coupled to Godot minor versions | Overkill for tabletop dioramas; heightfield-only (no overhangs); adds native build maintenance |
| **(B2) `Zylann/godot_heightmap_plugin`** | Pure GDScript heightmap terrain; declared **MIT** *(raw `LICENSE` unread)* | **Low:** GDScript only | Maintenance-only; heightfield-only; custom terrain shaders clash with stylized cel look |
| **(C) 2.5D Plate + 3D Diorama** *(Continent variant)* | Painted continent plate (`Sprite3D`/plane) switching to 3D `RegionDiorama3D` | **Zero** plugins | Matches painterly `#96` art immediately while focusing 3D budget on dioramas |
| **(D) WebView / `three.js`** (`godot_wry`, `gdcef`, `godot-cef`) | OS WebView (`godot_wry`) or Chromium OSR (`gdcef`, `godot-cef`); declared **MIT** *(raw `LICENSE`s unread)* | **Severe:** `gdcef`/`godot-cef` add **500–700+ MB** CEF binaries + IPC; `godot_wry` is Linux **X11 only**, no transparency | Rejected: duplicates Forward+, bloats exports, or breaks Wayland/3D layering |

### 1.2 Verified Godot 4.x Forward+ Built-Ins

- **Auto GLB LOD & HLOD:** [Mesh LOD](https://docs.godotengine.org/en/stable/tutorials/3d/mesh_lod.html) (`high` · `official docs`): `"The meshoptimizer library is used for LOD mesh generation behind the scenes."` Verified in `game/art/models/dagger/dagger.glb.import` (`generate_lods=true`, `create_shadow_meshes=true`). [Visibility ranges](https://docs.godotengine.org/en/stable/tutorials/3d/visibility_ranges.html) (`high` API / `medium` Forward+ wording · `official docs`): `"Along with Mesh level of detail (LOD) and Occlusion culling, visibility ranges are another tool to improve performance in large, complex 3D scenes."` `GeometryInstance3D` `FADE_SELF`/`FADE_DEPENDENCIES` work in Forward+ (Mobile/Compatibility pop-in; exact sentence unread — §5).
- **Toon Shading & Instancing:** [BaseMaterial3D](https://docs.godotengine.org/en/stable/classes/class_basematerial3d.html) (`high` · `official docs`): `"DiffuseMode DIFFUSE_TOON = 3"` — `"Uses a hard cut for lighting, with smoothing affected by roughness."` Pair with spatial `next_pass` `cull_front` outlines in Godot (avoid Blender Cycles baked hulls per `handmade-tools-trial-blender.md:38–52`). [MultiMeshInstance3D](https://docs.godotengine.org/en/stable/classes/class_multimeshinstance3d.html) (`high` · `official docs`): `"MultiMeshInstance3D is a specialized node to instance GeometryInstance3Ds based on a MultiMesh resource."`
- **2D Pins, Picking & Camera:** [Camera3D](https://docs.godotengine.org/en/stable/classes/class_camera3d.html) (`high` · `official docs`): `unproject_position` (`"Returns the 2D coordinate in the Viewport rectangle that maps to the given 3D point in world space."`) guarded by `not is_position_behind()` + viewport bounds. Picking via [CollisionObject3D](https://docs.godotengine.org/en/stable/classes/class_collisionobject3d.html) (`Area3D.input_event`), focus via [Tween](https://docs.godotengine.org/en/stable/classes/class_tween.html) (`TRANS_CUBIC`), embedded viewport via [SubViewport](https://docs.godotengine.org/en/stable/classes/class_subviewport.html), moods via `WorldEnvironment` + `DirectionalLight3D`.
- **WebView Rejections:** `doceazedo/godot_wry` ([GitHub](https://github.com/doceazedo/godot_wry), `high` · `code`) is Linux X11-only with no transparency; `Lecrapouille/gdcef` ([GitHub](https://github.com/Lecrapouille/gdcef)) and `dsh0416/godot-cef` ([GitHub](https://github.com/dsh0416/godot-cef), 2025–2026; `high` · `code`) add 500–700+ MB binaries, omit proprietary codecs, and need ~100 GB disk to build.

### 1.3 Option A (Fade/Cut Scene Switch) vs. Option B (Continuous Camera Dive)

Precision baseline: [Large world coordinates](https://docs.godotengine.org/en/stable/tutorials/physics/large_world_coordinates.html) (Godot 4 stable; `high` · `official docs`) — `"Open world games with a playable on-foot area not exceeding 8192×8192 meters (centered around the world origin)... the level of precision remains acceptable within that range."`

- **Option A — Fade/Cut Scene Switch (`ContinentMap3D` ↔ `RegionDiorama3D`, recommended W1):** Low effort; each scene sits at `(0, 0, 0)` (~50–100 units) with crisp PSSM shadows, clean `near`/`far` planes, per-region bespoke `WorldEnvironment` lighting, and instant `reduced_motion` cut. Keeps the same `world_map.json` contract so a dive tween can be added later.
- **Option B — Same-Scene Continuous Dive:** Seamless lighting, but extreme continent-to-tabletop scale ratios starve PSSM shadow texels and risk depth z-fighting unless clip planes, HLOD `visibility_parent` margins, and shadow cascades are dynamically tweened.

### 1.4 Runeterra UX, Label Decluttering & Accessibility

- **Map of Runeterra:** Vivianette Ocasio, [Explore Runeterra](https://vivianetteocasio.com/explore-runeterra) (launched 2018; `high` · `blog`) emphasizes persistent borders (`"Preserving political borders at all zoom states was very important for players..."`) and tiered reveal (`"Interactive elements on the map had modular rollovers that revealed images, champion avatars, type, and basic descriptions... Upon clicking an interactive element, the content panel would expand..."`) plus full-modal art galleries separating Art POIs from Story POIs. Riot [Explore Runeterra FAQ](https://support-leagueoflegends.riotgames.com/hc/en-us/articles/14739501534099-Explore-Runeterra-FAQ) (`high` · `official docs`) confirms desktop+mobile WebGL design; secondary portfolios ([craig-parkinson.com/project/runeterra](https://craig-parkinson.com/project/runeterra), [tylerlahaie.com/riot-interactive-map-of-runeterra](https://tylerlahaie.com/riot-interactive-map-of-runeterra); `medium` · `blog`, quotes unread — §5) corroborate animated landmark nodes.
- **Dynamic Labeling:** Been, Daiches & Yap, *"Dynamic Map Labeling"*, *IEEE TVCG* 2006 ([DOI: 10.1109/TVCG.2006.136](https://doi.org/10.1109/TVCG.2006.136); `high` · `peer-reviewed study`): `"The first is to avoid label popping and other artifacts that cause confusion and interrupt navigation, and the second is to label at interactive speed."` **Proposal:** monotonic `zoom_band` (`world`/`region`/`site`) + integer `priority` + greedy screen-space `Rect2` AABB overlap rejection + ~5% hysteresis alpha-fade.
- **Accessibility:** Microsoft [XAG 101](https://learn.microsoft.com/en-us/gaming/accessibility/xag-101-text-display) (`high` · `official docs`; `"For context, a 5.5" screen with a 1080p resolution is roughly 400 DPI."`; pixel table unread — §5) and [XAG Version History (107 & 117)](https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines-version-history) (`high` · `official docs`; `"XAG 117: Visual Distractions and Motion Settings"` covering camera/FOV motion sickness). **Proposal:** full mouse + keyboard/gamepad parity (Tab/LB-RB/D-pad pin cycling with focus ring, WASD/Left Stick pan, `+/-`/Triggers zoom), scalable UI font, and `reduced_motion` instant jump/fade.

---

## 2. Kitbash Assets, Blender 5.3 & Image-to-3D Licence Audit

Aligned with `docs/planning/research/owner-decisions.md` (free-registration commercial licences allowed once verbatim terms are checked; NC tools = internal research only; standalone GPL tool outputs permitted without linking GPL code).

### 2.1 Master Licence & Helper-Trap Matrix

| Source / Model | Code / Weights Licence | Helper / Dependency Traps | VRAM / Format | Shipped-Game Track | Conf. |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Kenney** (*Fantasy Town/Castle/Nature*) | N/A · **CC0 1.0** | None (trademark excluded) | `.glb/.fbx/.obj` | **Shippable — Clean** | High |
| **Quaternius** (*Medieval/Nature/Fantasy*) | N/A · **CC0 1.0** | None in-game (asks no raw pack resale) | `.glb/.fbx/.obj` | **Shippable — Clean** | High |
| **Poly Haven** (HDRIs, PBR, 3D) | N/A · **CC0 1.0** | None | `.gltf/.blend/.exr` | **Shippable — Clean** | High |
| **KayKit** (*Medieval Hex, Dungeon*) | N/A · **Free: CC0 1.0**; Paid *Extra*/*Source*: **non-CC0** | Audit paid tier terms before buying | `.gltf/.fbx/.obj` | **Shippable — Clean (Free)** | High |
| **Blender 5.3 (`bpy`)** | **GPL-3.0** · **User-owned outputs** | Offline CLI only; never link `bpy` in game | CPU; `.glb` | **Shippable — Clean** | High |
| **Instant Meshes** (`wjakob/instant-meshes`) | **BSD-3-Clause** · N/A | None (headless CLI `-o/-f/-v/-d/-r`) | CPU; `.obj` | **Shippable — Clean** | High |
| **TripoSR** (`VAST-AI-Research/TripoSR`) | **MIT** · **MIT** | `rembg` (MIT), `u2net`/`dino-vitb16` (Apache-2.0), `torchmcubes` (MIT); zero NC traps | ~6 GB; vertex-color `.glb` | **Shippable — Clean** *(weak on architecture)* | High |
| **TripoSG** (`VAST-AI-Research/TripoSG`) | **MIT** · **MIT** | **TRAP:** defaults to `RMBG-1.4` (**NC**); `DINOv2` Apache-2.0; untextured | ≥8 GB; untextured | **Shippable ONLY IF** `RMBG-1.4` → MIT `BiRefNet`/`ToonOut` + Blender textures | High |
| **SF3D** (`Stability-AI/stable-fast-3d`) | **Stability AI Community** (both) | Free commercial `<$1M` gross rev + **registration**; custom baker (no `nvdiffrast`); avoid GPL `gpytoolbox.copyleft` | ~6–8 GB; UV PBR `.glb` | **Conditional Shippable** (`<$1M` + register + read terms + no `copyleft`) | High |
| **SPAR3D** (`Stability-AI/stable-point-aware-3d`) | **Stability AI Community** (both) | Same `<$1M` + registration; custom baker; **audit raw `requirements.txt` for `nvdiffrast`** | ~10.5 GB (~7 GB low-VRAM); PBR `.glb` | **Conditional Shippable** (same + `requirements.txt` audit) | Med-High |
| **TRELLIS v1** (`microsoft/TRELLIS`) | **MIT** · **MIT** | **TRAP:** `postprocessing_utils.py` (`to_glb`, `_fill_holes`, Issue #298) calls **`nvdiffrast` (NC)** | ~8–16 GB; PBR `.glb` | **Internal Research Only** unless `nvdiffrast` replaced | High |
| **TRELLIS.2** (`microsoft/TRELLIS.2-4B`) | **MIT** · **MIT** | **3 TRAPS:** `RMBG-2.0` (**NC**, RGBA bypassable); `nvdiffrast` (**NC**, `setup.sh`/Issue #22); **`facebook/dinov3`** (**Meta gated licence**) | ≥24 GB; PBR `.glb` | **Internal Research Only** unless all 3 remediated + owner approves `DINOv3` | High |
| **Hunyuan3D-2.0 & 2.1** (`Tencent-Hunyuan`) | **Tencent Community** (both) | **HARD EU/UK/SK EXCLUSION** (+ 1M MAU cap, competing-model ban); 2.1 stayed Community | High VRAM; PBR | **Blocked in EU/UK/SK** (unusable from Portugal) | High |
| **Hunyuan3D-2.5** (Tencent, 2025) | **Tencent Community / API** | 10B LATTICE via Tencent Cloud API (`3d.hunyuanglobal.com`) | Cloud API | **Internal Research / API Audit Only** | Med |
| **InstantMesh** (`TencentARC/InstantMesh`) | **Apache-2.0** · **Apache-2.0 + NC upstream** | **2 TRAPS:** `zero123plus-v1.2` weights (**CC-BY-NC-4.0**) + `requirements.txt` pins **`nvdiffrast` (NC)** | Med-High; `.obj` | **Internal Research Only** | High |

### 2.2 Verified Primary Quotes — Kitbash, Blender 5.3 & Helper Traps

- **Kitbash CC0 & Retopo:** **Kenney** ([kenney.nl/assets](https://kenney.nl/assets)), **Quaternius** ([quaternius.com](https://quaternius.com/)), **Poly Haven** ([polyhaven.com/license](https://polyhaven.com/license)), and **KayKit Free Packs** ([kaylousberg.itch.io](https://kaylousberg.itch.io/), >200 modular `.gltf` pieces/pack) are CC0 1.0 (`high` · `official docs`). CC0 1.0 legal code on Poly Haven: *"Affirmer hereby overtly, fully, permanently, irrevocably and unconditionally waives, abandons, and surrenders all of Affirmer's Copyright and Related Rights... for any purpose whatsoever, including without limitation commercial, advertising or promotional purposes."* **Instant Meshes** ([LICENSE.txt](https://github.com/wjakob/instant-meshes/blob/master/LICENSE.txt), `high` · `licence text`) is `BSD-3-Clause` (*"Redistribution and use in source and binary forms, with or without modification, are permitted..."*).
- **Blender Output Exemption & Local 5.3 Pipeline:** [Blender License](https://www.blender.org/about/license/) (`high` · `official docs`): *"What you create with Blender is your sole property. All your artwork – images or movie files – including the .blend files and other data files Blender can write, is free for you to use as you like."* Locally verified (`.agent/skills/blender/SKILL.md:1–35`, `docs/planning/handmade-tools-trial-blender.md:34–94`, `game/tools/art/blender/dagger_model.py:142–227`, `high` · `code`): `CUDA_VISIBLE_DEVICES= "$B" -b --factory-startup --python <script.py>` runs CPU-safely in ~2 s (single root Empty, `export_apply=True`, `export_yup=True`, optional Draco; assign `ls.linestyle = bpy.data.linestyles.new("ink")` for 5.3 Cycles Freestyle turntables).
- **Helper Trap 1 — `NVlabs/nvdiffrast` (NC):** [LICENSE.txt](https://github.com/NVlabs/nvdiffrast/blob/main/LICENSE.txt) §3.3 (`high` · `licence text`): *"The Work and any derivative works thereof only may be used or intended for use non-commercially,"* strictly *"for research or evaluation purposes only."*
- **Helper Trap 2 — `briaai/RMBG-1.4/2.0` (NC, swappable):** [HF RMBG-2.0](https://huggingface.co/briaai/RMBG-2.0) / [1.4](https://huggingface.co/briaai/RMBG-1.4) (`high` · `official docs`) are CC-BY-NC-4.0 / NC. Clean MIT drop-in swaps: `ZhengPeng7/BiRefNet` ([HF](https://huggingface.co/ZhengPeng7/BiRefNet), MIT), `joelseytre/toonout` ([HF](https://huggingface.co/joelseytre/toonout), MIT), or `danielgatis/rembg` ([GitHub](https://github.com/danielgatis/rembg), MIT + `u2net` Apache-2.0). Passing RGBA input to `TRELLIS.2` skips `RMBG-2.0`.
- **Helper Trap 3 — `facebook/dinov3` (Meta Gated Licence):** Unlike Apache-2.0 `DINOv2`, `TRELLIS.2` uses `facebook/dinov3-vitl16-pretrain-lvd1689m`. [LICENSE.md](https://github.com/facebookresearch/dinov3/blob/main/LICENSE.md) §1.a (`high` · `licence text`): *"You are granted a non-exclusive, worldwide, non-transferable and royalty-free limited license under Meta's intellectual property or other rights owned by Meta embodied in the DINO Materials..."* §1.b adds `"Built with DINOv3"` notice and military/ITAR bans; owner must read full text before any commercial use.
- **Hard Geo-Block — Hunyuan3D-2.0 / 2.1:** [HF Hunyuan3D-2](https://huggingface.co/tencent/Hunyuan3D-2) & [2.1](https://huggingface.co/tencent/Hunyuan3D-2.1) (`high` · `licence text`): *"THIS LICENSE AGREEMENT DOES NOT APPLY IN THE EUROPEAN UNION, UNITED KINGDOM AND SOUTH KOREA AND IS EXPRESSLY LIMITED TO THE TERRITORY, AS DEFINED BELOW."* (Plus 1M MAU cap and competing-model ban.) Unusable from Portugal (`Europe/Lisbon`).

---

## 3. Lore-Pin Data Model & Rogue Play Integration Contract

### 3.1 Local Repo Contracts & Canon Guardrails (`high` · `code`)

- **Sibling namespace:** Preserve 2D run-map files (`game/{scenes,scripts}/map/*`, `game/tests/map_*_smoke.gd`); isolate the 3D lore atlas in `game/{scenes,scripts,data,art/models}/world_map/`.
- **Export & Dashboard:** `game/export_presets.cfg:10–11` (`include_filter="data/**/*.json,scripts/build_stamp.json"`) auto-packs `game/data/world_map/*.json` and strips `art/concepts/*`, so shipping plates/models belong under `game/art/{models/world_map,world_map}/`. The dashboard already serves `.glb` models from `game/art/models/` (`library="art_models"`, `control/src/desk/media.py:37`).
- **AssetManifest, Tiers & i18n:** `game/data/assets/manifest.json` (`schema_version: 1`, 119 rows) has no `model` rows yet; add `load_scene(id) -> PackedScene` to `game/scripts/ui/asset_manifest.gd`. Hand-authored Blender `.glb` (`origin: "human"`) needs no `ai-register.csv` row (`manifest-v2.md:46–54`); neutral map assets are `T0` (`game_design_document.md:38`) while linked `T1`/`T2` stills resolve via `AssetManifest.get_tier(id)`. Use dot-separated `snake_case` `tr()` keys matching `game/i18n/strings.csv` (`zh-CN`/`ko`/`ja`).
- **Canon Guardrail (`lore_bible.md:34–62`, `run_structure.md:55–60, 221–241`):** Lore Bible notes *"The world is a set of staged duelling spaces, not a named continent, city or calendar"* and *"No faction list, heraldry or political map exists"* (predating `#94`/`#96`). Mark non-canon names `TODO(owner)` and keep `faction_id` an open string (`iron_conservatory`, `flesh_smiths`, `eastern_empire`, plus `#94` `church`, `confederation`, `covert_org`).

### 3.2 Proposed Schema (`game/data/world_map/world_map.json`)

Decoupled anchors (`world_uv` on continent plate + `node_anchor` matching a named Blender `Empty` such as `Pin_ExamHall` inside the `.glb`) survive Blender re-exports without coordinate drift:

```json
{
  "schema_version": 1,
  "continent": {
    "id": "continent_draft_todo_owner", "plate_asset_id": "world_map.plate.continent_eval",
    "regions": [{
      "id": "iron_conservatory", "title_key": "world_map.region.iron_conservatory.title",
      "faction_id": "iron_conservatory", "banner_asset_id": "ui.faction.conservatory_banner",
      "diorama_model_id": "world_map.model.iron_conservatory", "world_uv": [0.42, 0.58],
      "camera_preset": { "yaw_deg": 35, "pitch_deg": -32, "distance": 26 },
      "mood_presets": ["daylight", "velvet_dusk"], "unlock_rules": [{ "type": "always" }]
    }]
  },
  "pins": [
    {
      "id": "conservatory_exam_hall", "region_id": "iron_conservatory", "kind": "landmark",
      "zoom_band": "site", "priority": 100, "node_anchor": "Pin_ExamHall",
      "title_key": "world_map.pin.conservatory_exam_hall.title",
      "blurb_key": "world_map.pin.conservatory_exam_hall.blurb",
      "body_key": "world_map.pin.conservatory_exam_hall.body",
      "gallery_asset_ids": ["bg.iron_conservatory_hall"], "min_tier": "T0",
      "unlock_rules": [{ "type": "stage_reached", "target": "stage_1" }]
    },
    {
      "id": "post_exam_field_note", "region_id": "iron_conservatory", "kind": "codex",
      "zoom_band": "site", "priority": 90, "node_anchor": "Pin_VelvetSalon",
      "title_key": "world_map.pin.post_exam_field_note.title",
      "blurb_key": "world_map.pin.post_exam_field_note.blurb",
      "body_key": "world_map.pin.post_exam_field_note.body",
      "gallery_asset_ids": [], "min_tier": "T0",
      "unlock_rules": [{ "type": "boss_defeated", "target": "thalassa" }]
    }
  ]
}
```

Supported `unlock_rules[].type` hooks map directly to canon state (`lore_bible.md:107, 220–227`, `run_structure.md:221–241`): `always`, `stage_reached`, `boss_defeated`, `elite_encountered`, `elite_defeated`, `pair_gate_completed`, `content_tier_max`.

---

## 4. Proposed Vertical Slice vs. Backlog & Owner Decisions

Per `research-phase-roadmap.md` §6, Week 1 protects **Lanes 1–3** (animator/extractor, combat/3D-guided slash, dashboard). We propose scheduling this unblocked **~1–1.5 day slice** in **early Week 2** (or Week 1 if owner-promoted), needing neither `#96` lock nor image-to-3D downloads:

1. **Blender 5.3 diorama (`game/tools/art/blender/conservatory_diorama.py` → `game/art/models/world_map/iron_conservatory.glb`):** low-poly cel-palette **Stage 1: The Iron Conservatory** (`#1E1824`, `#24283B`, `#FFF5E4`, `#D69A3A`, `#5C2A5A`), 1 root Empty, 4 landmark silhouettes (Exam Hall, Velvet Salon, Charred Courtyard, Infirmary/Spire), 4 `Pin_*` empties, + Cycles CPU turntable (`art_models`).
2. **Eval continent plate (`game/art/world_map/continent_eval_greybox.png`):** cel-parchment greybox (`draft`/`TODO(owner)`), 1-row swap once `#96` (`ak6-01..20.jpg`) is picked.
3. **Godot 4.7 Forward+ scene (`game/scenes/world_map/world_map.tscn`, `game/scripts/world_map/{world_map_controller,camera_rig,pin_overlay}.gd`):** fade/cut switch, orbit/pan/zoom/focus `Tween`, toon+outline shader, daylight/velvet-dusk & High/Low toggles, `rogue_play_widgets.tres` lore drawer (`tr()`), zoom-band + greedy 2D AABB decluttering, keyboard/gamepad focus + `reduced_motion`.
4. **Data & smoke test (`game/data/world_map/world_map.json`, `game/tests/world_map_smoke.gd`):** verifies JSON load, `Pin_*` resolution, zoom-band filter, `thalassa` gate, tier gating, and fallback.

**Week 2+ backlog:** `#96` relief continent mesh, Stages 2–3 dioramas (`Quicksilver Gallery`, `Sovereign Sanctum`, `Eastern Empire`), CC0 Kenney/Quaternius/KayKit dressing pass, animated landmarks, optional dive-in transition.

**Owner Decisions:** (1) Pure **codex/lore atlas** or also **stage launcher**? (2) **Option A (Fade/Cut)** vs. **Option B (Continuous Dive)** for first slice? (3) Keep in **early Week 2** (protecting Week-1 Lanes 1–3) or promote into **Week 1**?

---

## 5. What Could Not Be Found (Explicit Verification Boundaries)

1. **Unread full raw `LICENSE` files:** Full verbatim bodies were not retrieved for `Zylann/godot_heightmap_plugin`, `doceazedo/godot_wry`, `Lecrapouille/gdcef`, `dsh0416/godot-cef`, **KayKit paid *Extra*/*Source* EULA**, **Stability AI Community License** (`https://stability.ai/community-license-agreement`), or the remainder of **Meta `DINOv3` `LICENSE.md`** beyond §1.a/b. Owner should inspect verbatim text of Stability AI or Meta `DINOv3` before commercial registration/use.
2. **Unread generator import paths:** `microsoft/TRELLIS.2` `o_voxel/o_voxel/postprocess.py` (whether `to_glb` itself calls `nvdiffrast`) and `o-voxel`/`cumesh`/`flexgemm` submodule `LICENSE` files; `SPAR3D` raw `requirements.txt` (`nvdiffrast` absence + `transparent-background` licence); `SF3D` call sites for GPL `gpytoolbox.copyleft`; `Hunyuan3D-2.5` standalone open-weight `LICENSE` availability.
3. **Secondary wording gaps:** Exact Forward+-only sentence on `docs.godotengine.org/.../visibility_ranges.html`; verbatim quotes/dates from `craig-parkinson.com/project/runeterra` and `tylerlahaie.com/riot-interactive-map-of-runeterra`; primary studio postmortems for AAA map AABB decluttering (grounded in Been et al. 2006 IEEE TVCG instead); `XAG 101` pixel-height table; official `godotengine.org/releases/` URLs for Godot 4.6/4.7 dates (`2026-01-26` / `2026-06-18` came from release trackers).

— **Gemini-B (Fernandes's)**

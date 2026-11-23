# UI Icon Spec — Cel-Style Vector Kit & First 6 Icons (T147)

**Date:** 2026-11-23
**Author:** Gemini (`agent/gemini`)
**Status:** Ready for Kimi (T149 SVG authoring + Inkscape export), Mistral (T151 validator/schema check), and Cursor (T153 `card_browser.gd` & `card_frame.tscn` wiring)
**Style Rule:** Illustrated **cel-style vector art only** — **no pixel art** (owner decision 6). Every icon shares the same hand-inked outline language, flat 2-tone cel shading, and card-art palette as the character illustrations.

---

## 1. Shared Template Specification (`game/art/ui/icons/_template.svg`)

Kimi (T149) authors `game/art/ui/icons/_template.svg` as the canonical blank starting canvas for all UI icons. Every shipped icon SVG under `game/art/ui/icons/<id>.svg` must conform to this template and pass Mistral's validator (T151).

### 1.1 Canvas, Safe Area & Export Rules

| Property | Spec | Notes |
| --- | --- | --- |
| **ViewBox** | `0 0 128 128` (`width="128" height="128"`) | Canonical master grid; never omit `viewBox`. |
| **Safe Padding** | `8 px` all sides | Active silhouette lives inside `x ∈ [8, 120]`, `y ∈ [8, 120]` (`112 × 112` safe box). No strokes, glow tips, or arrowheads may clip against the `0` or `128` edges. |
| **Background** | Transparent (`--export-background-opacity=0`) | No opaque backing rectangle inside exported icons (only an optional hidden guide layer in `_template.svg` that is stripped/hidden on export). |
| **SVG Dialect** | Plain SVG 1.1 / 2.0 (`.svg`) | **No** `<script>`, **no** external `href`/`xlink:href` URLs, **no** embedded raster `<image>` tags, **no** CSS `@import` or remote fonts. Convert any text or glyph shapes to `<path>` before commit. |
| **Raster Exports** | `32×32` and `128×128` PNGs via Inkscape CLI | Exported to `game/art/ui/icons/png/<id>_32.png` and `<id>_128.png` (tracked; `exports/` is gitignored — T161) using `inkscape <in>.svg --export-type=png --export-filename=<out>.png --export-width=<N> --export-height=<N> --export-background-opacity=0` (see `.agent/skills/inkscape/SKILL.md`). |
| **Manifest IDs** | `ui.icon.<id>` | Matches asset manifest convention (`ui.icon.cost`, `ui.icon.stance_flip`, `ui.icon.face_composure`, `ui.icon.face_abandon`, `ui.icon.target_single`, `ui.icon.target_all`). |

### 1.2 Cel-Style Linework & Shading Rules

- **Primary outer silhouette stroke:** `4 px` in Ink (`#1E1824`), `stroke-linejoin="round"`, `stroke-linecap="round"`. At `32 px` (`0.25×` scale) this resolves cleanly to `1.0 px` without dissolving or muddying.
- **Secondary / inner detail stroke:** `2.5 px` in Ink (`#1E1824`) or dark shadow tone, `stroke-linejoin="round"`, `stroke-linecap="round"`. Never use strokes thinner than `2.0 px` on the `128 px` canvas (they drop below `0.5 px` at `32 px` and alias away).
- **Light direction:** Strictly **up-left (`315°`)**.
  - **Specular / rim highlight:** Crisp flat band or crescent on the **upper-left** edge (`3–5 px` wide on the `128 px` canvas).
  - **Cel shadow:** Single hard-edged flat shadow band on the **lower-right** side (no soft Gaussian blurs, no radial gradients, no airbrushed drop shadows).
- **Detail budget:** Maximum **1 bold outer silhouette + 2–3 inner cel details** per icon. If a detail cannot be read at `32 px`, omit it or merge it into the main cel shade band.

### 1.3 Card-Art Palette Tokens

All 6 icons draw from the shared card-art palette (matching the blazer mustard, hair/trim plum, skirt navy, and ink linework):

| Token | Hex | Role |
| --- | --- | --- |
| `ink` | `#1E1824` | Outer silhouette (`4 px`), inner linework (`2.5 px`), deep eye/core cutouts |
| `plum_base` | `#5C2A5A` | Primary mystic/stance fill |
| `plum_light` | `#8F4B88` | Mid-highlight cel band on plum surfaces |
| `plum_hi` | `#D98CD2` | Upper-left specular accent on plum/abandon elements |
| `mustard_base` | `#D69A3A` | Primary energy/cost & trim fill (matches blazer) |
| `mustard_light` | `#F2C56B` | Upper-left cel highlight on gold/mustard |
| `mustard_shadow` | `#9A661C` | Lower-right cel shadow on gold/mustard |
| `navy_base` | `#252A4A` | Primary composed/steel/target body fill (matches skirt) |
| `navy_light` | `#3E4878` | Upper-left cel highlight on navy surfaces |
| `navy_shadow` | `#16192E` | Lower-right cel shadow on navy surfaces |
| `abandon_crimson` | `#C9366E` | High-energy accent for Abandon face & hostile target core |
| `abandon_shadow` | `#851D48` | Lower-right cel shadow on crimson surfaces |
| `ivory_hi` | `#FFF5E4` | Crisp specular gleam dots / star glints / steel edge glint |

---

## 2. First 6 UI Icons Specification

Each icon below specifies its manifest ID, proposed display name, exact silhouette, 2–3 inner cel details, `32 px` vs `128 px` reading targets, colour roles, and exact UI locations in `game/scripts/ui/card_browser.gd` and `card_frame.tscn`.

---

### 2.1 `cost` — Action Cost Gem

- **Manifest ID:** `ui.icon.cost`
- **Proposed Name:** `Cost` (Action Cost)
- **File:** `game/art/ui/icons/cost.svg`
- **Exact Silhouette:** A bold, slightly tall **hexagonal faceted diamond/gem** (`width ~84 px`, `height ~104 px`, centered in `[8, 120]`), with crisp chamfered top/bottom points and a subtle 2-point horizontal notch at the equator so it reads as a cut energy crystal rather than a generic circle or square.
- **Inner Details (3):**
  1. **Upper-left beveled facet** filled with `mustard_light` (`#F2C56B`) plus a crisp `ivory_hi` (`#FFF5E4`) diagonal glint bar.
  2. **Lower-right shadow facet** filled with `mustard_shadow` (`#9A661C`) separated by a clean `2.5 px` `ink` facet rib.
  3. **Central recessed inner diamond** (`mustard_base` `#D69A3A`) that gives depth at `128 px` without crowding the center (allows a numeral to sit beside or over it cleanly).
- **Readability Targets:**
  - **At `32 px`:** Instantly reads as a bright gold/mustard faceted energy crystal / mana pip; unmistakable against both dark card frames and parchment inspector rows.
  - **At `128 px`:** Shows clean hand-inked cel bevels, crisp upper-left ivory gleam, and warm mustard-to-ochre cel shading.
- **Colour Roles:** Outer stroke `ink`; main body `mustard_base`; upper-left highlight `mustard_light` + `ivory_hi`; lower-right shadow `mustard_shadow`.
- **UI Locations:**
  - `game/scripts/ui/card_browser.gd`: next to `Cost` label (`ui.card_browser.cost`, L255) in the card inspector panel, and optionally as a small `16–20 px` leading glyph on the `Cost0` / `Cost1` / `Cost2` filter chips (L116–118).
  - `card_frame.tscn`: top-left cost badge frame (or leading icon beside the cost number on the card header).

---

### 2.2 `stance_flip` — Stance Flip Arrows

- **Manifest ID:** `ui.icon.stance_flip`
- **Proposed Name:** `Stance Flip`
- **File:** `game/art/ui/icons/stance_flip.svg`
- **Exact Silhouette:** Two bold, interlocking **curved crescent arrows forming a broken circular cycle** (`diameter ~104 px`) — an upper arc sweeping clockwise left-to-right into a wide triangular arrowhead at ~2 o'clock, and a lower arc sweeping clockwise right-to-left into a matching arrowhead at ~8 o'clock, with a small 4-point diamond spark centered in the hollow core.
- **Inner Details (3):**
  1. **Dual-tone split between the two arcs:** upper arc in `navy_base` / `navy_light` (evoking Composure) and lower arc in `plum_base` / `abandon_crimson` (evoking Abandon), immediately signaling a flip between the two faces.
  2. **Upper-left specular edge** (`ivory_hi` / `plum_hi`) along the outer upper rim of each arrowhead.
  3. **Center 4-point diamond spark** (`mustard_light` `#F2C56B` with `ink` outline) anchoring the rotation axis.
- **Readability Targets:**
  - **At `32 px`:** Unmistakable "swap / flip" circular arrows with clear daylight gap (`≥ 8 px` on `128 px` canvas → `≥ 2 px` at `32 px`) between arrow tips and tails so it never merges into a solid donut.
  - **At `128 px`:** Reads as a deliberate Composure↔Abandon stance reversal, with crisp cel bevels on the arrowheads and a golden pivot spark.
- **Colour Roles:** Outer stroke `ink`; upper arrow `navy_base` (highlight `navy_light`, shadow `navy_shadow`); lower arrow `plum_base` (highlight `plum_light`, shadow `ink` edge); center spark `mustard_light` with `ivory_hi` glint.
- **UI Locations:**
  - `game/scripts/ui/card_browser.gd`: next to `StanceFlip` badge/row (`ui.card_browser.stance_flip`, L267–269) in the inspector when `card.flips_stance` is true.
  - `card_frame.tscn`: stance-flip indicator badge on cards that flip stance upon play.

---

### 2.3 `face_composure` — Composure Face Emblem

- **Manifest ID:** `ui.icon.face_composure`
- **Proposed Name:** `Composure`
- **File:** `game/art/ui/icons/face_composure.svg`
- **Exact Silhouette:** A symmetrical, upright **pointed shield-crescent / calm guarded eye-blade** — specifically a sleek **vertical diamond-shield** (`width ~88 px`, `height ~108 px`) with a crisp flat top crown and a clean tapered bottom point, unmistakably disciplined, balanced, and defensive/measured.
- **Inner Details (3):**
  1. **Vertical center ridge / blade spine** dividing the shield cleanly into a lit left plane (`navy_light` `#3E4878`) and a shaded right plane (`navy_base` `#252A4A` → `navy_shadow` `#16192E`).
  2. **Inset gold/mustard chevron band** (`mustard_base` `#D69A3A` with `mustard_light` upper-left bevel) forming a calm geometric crown across the upper third.
  3. **Single crisp `ivory_hi` vertical gleam** along the upper-left bevel edge.
- **Readability Targets:**
  - **At `32 px`:** Reads immediately as a crisp, upright **navy-and-gold shield/crest** — cool, controlled, symmetrical, and geometrically distinct from `face_abandon` even in pure grayscale or silhouette-only.
  - **At `128 px`:** Shows the disciplined two-plane cel shading, gold trim chevron matching the blazer/skirt uniform, and clean `4 px` ink silhouette.
- **Colour Roles:** Outer stroke `ink`; shield body `navy_base` (left plane `navy_light`, lower-right shadow `navy_shadow`); inner chevron `mustard_base` / `mustard_light`; gleam `ivory_hi`.
- **UI Locations:**
  - `game/scripts/ui/card_browser.gd`: leading icon for `FaceComposure` section header (`ui.card_browser.face.composure`, L278) in the card inspector.
  - `card_frame.tscn`: Composure face emblem in the card header / face toggle.

---

### 2.4 `face_abandon` — Abandon Face Emblem

- **Manifest ID:** `ui.icon.face_abandon`
- **Proposed Name:** `Abandon`
- **File:** `game/art/ui/icons/face_abandon.svg`
- **Exact Silhouette:** An **asymmetrical rising 3-tongue cel flame / jagged flared burst** (`width ~98 px`, `height ~108 px`) sweeping dynamically upward and slightly right, with a wide cupped base and three sharp curved tips. Completely distinct silhouette from `face_composure`'s calm symmetrical shield.
- **Inner Details (3):**
  1. **Nested inner flame core** in `mustard_light` (`#F2C56B`) rising from the lower-center base, separated by a crisp `2.5 px` `ink` contour.
  2. **Two-tone outer flame cel shade:** upper-left sweeping edge in `abandon_crimson` (`#C9366E`) with a thin `plum_hi` (`#D98CD2`) rim highlight; lower-right curve shaded in `plum_base` (`#5C2A5A`) / `abandon_shadow` (`#851D48`).
  3. **One detached upper-left ember teardrop** (`mustard_light` with `ink` outline, `≥ 10 px` diameter) floating cleanly inside the safe box to sell kinetic heat without cluttering `32 px`.
- **Readability Targets:**
  - **At `32 px`:** Reads immediately as an intense **crimson-plum-and-gold flame** — wild, asymmetrical, warm/high-energy, impossible to confuse with `face_composure` in colour or monochrome.
  - **At `128 px`:** Shows clean cel-shaded flame tongues, crisp plum/crimson separation, glowing golden core, and kinetic ember accent.
- **Colour Roles:** Outer stroke `ink`; outer flame `abandon_crimson` + `plum_base` / `abandon_shadow`; upper-left rim `plum_hi`; inner core & ember `mustard_light` + `ivory_hi` glint.
- **UI Locations:**
  - `game/scripts/ui/card_browser.gd`: leading icon for `FaceAbandon` section header (`ui.card_browser.face.abandon`, L285) in the card inspector.
  - `card_frame.tscn`: Abandon face emblem in the card header / face toggle.

---

### 2.5 `target_single` — Single Target Reticle

- **Manifest ID:** `ui.icon.target_single`
- **Proposed Name:** `Single Target`
- **File:** `game/art/ui/icons/target_single.svg`
- **Exact Silhouette:** A bold **circular crosshair reticle** (`ring outer diameter ~84 px`, `ring thickness ~12 px`) pierced by **4 stubby cardinal ticks** (N/S/E/W extending `10 px` outside the ring, total span `104×104 px`), framing a single solid diamond/circle bullseye pip (`diameter ~24 px`) at the exact center.
- **Inner Details (3):**
  1. **Ring cel shading:** `navy_base` (`#252A4A`) ring body with an upper-left `navy_light` (`#3E4878`) arc highlight and lower-right `navy_shadow` (`#16192E`) band.
  2. **Four cardinal ticks** tipped in `mustard_base` (`#D69A3A`) / `mustard_light` (`#F2C56B`) so the crosshair snaps immediately against dark UI panels.
  3. **Center single bullseye pip** in `abandon_crimson` (`#C9366E`) with an upper-left `ivory_hi` (`#FFF5E4`) dot glint.
- **Readability Targets:**
  - **At `32 px`:** Instantly reads as a **single target crosshair** (one ring + four ticks + one red center dot), with wide negative space between the ring and center pip (`≥ 12 px` gap on `128 px` canvas → `≥ 3 px` at `32 px`).
  - **At `128 px`:** Clean cel-inked steel-navy ring, gold cardinal brackets, and bright crimson center lock.
- **Colour Roles:** Outer stroke `ink`; ring `navy_base` / `navy_light` / `navy_shadow`; cardinal ticks `mustard_base` / `mustard_light`; center pip `abandon_crimson` + `ivory_hi` glint.
- **UI Locations:**
  - `game/scripts/ui/card_browser.gd`: next to `TargetMode` row (`ui.card_browser.target_mode` / `card.target.single`, L256–259) when `target_mode == "single"`.
  - `card_frame.tscn`: target-mode badge on single-target cards.

---

### 2.6 `target_all` — All-Enemies Burst / Triple Reticle

- **Manifest ID:** `ui.icon.target_all`
- **Proposed Name:** `All Targets`
- **File:** `game/art/ui/icons/target_all.svg`
- **Exact Silhouette:** A **wide horizontal sweep of 3 overlapping target pips inside an open corner-bracketed frame** — specifically **3 bold diamond/circle target pips arranged in a shallow chevron** (left, center-raised, right; each `diameter ~26 px`, clearly separated by `≥ 8 px`) framed by **4 wide outward-pointing corner brackets** (`[ ]` at NW/NE/SW/SE spanning `108×92 px`) and a sweeping curved slash arc uniting all three pips.
- **Inner Details (3):**
  1. **Three target pips** filled in `abandon_crimson` (`#C9366E`) with `ivory_hi` upper-left glints and `4 px` `ink` outlines — the **3-dot cluster** is the primary `32 px` differentiator vs `target_single`'s 1 dot.
  2. **Four outer corner brackets** in `mustard_base` (`#D69A3A`) with `mustard_light` upper-left bevels and `navy_shadow` undersides, enclosing the group as an area/all-target lock.
  3. **Sweeping cel arc** (`plum_light` `#8F4B88` / `plum_hi` `#D98CD2`) curving behind the 3 pips to visually tie them into one multi-target sweep.
- **Readability Targets:**
  - **At `32 px`:** Immediately reads as **multiple targets ("all")** — three distinct red dots inside wide square corner brackets, unmistakably different from `target_single`'s single circular crosshair even in monochrome.
  - **At `128 px`:** Crisp cel-shaded corner brackets, sweeping plum energy arc connecting all three crimson pips, clean ink outlines throughout.
- **Colour Roles:** Outer stroke `ink`; 3 pips `abandon_crimson` + `ivory_hi`; corner brackets `mustard_base` / `mustard_light` / `mustard_shadow`; connecting sweep arc `plum_base` / `plum_light` / `plum_hi`.
- **UI Locations:**
  - `game/scripts/ui/card_browser.gd`: next to `TargetMode` row (`ui.card_browser.target_mode` / `card.target.all`, L256–259) when `target_mode == "all"`.
  - `card_frame.tscn`: target-mode badge on all-enemy cards.

---

## 3. `32 px` Legibility & QA Checklist

Every icon authored under `game/art/ui/icons/` (and exported to `32×32` and `128×128` PNGs) must pass all 8 checks before sign-off:

1. **No Pixel Art / No Blurs:** Pure vector cel-style shapes with crisp edges; zero Gaussian blur filters, zero raster `<image>` embeds, zero pixel-grid stair-stepping.
2. **Safe-Area Margin (`8 px`):** At `128×128`, every visible stroke (including half-stroke width) stays inside `[8, 120] × [8, 120]`; at `32×32`, at least `2 px` of transparent breathing room remains on all 4 sides.
3. **Stroke Floor (`≥ 4 px` outer / `≥ 2.5 px` inner):** At `32×32`, outer ink outlines remain unbroken (`~1 px` solid) and inner detail lines do not vanish or shimmer.
4. **Negative-Space Gap Floor (`≥ 8 px` at `128 px`):** Critical gaps (arrow tip-to-tail in `stance_flip`, ring-to-dot in `target_single`, dot-to-dot spacing in `target_all`) remain `≥ 2 px` open at `32×32` so shapes never fuse into blobs.
5. **Dual-Background Contrast Test:** Inspect `32×32` PNGs on **both** dark navy UI (`#16192E`) and warm light parchment (`#F4ECE0`). The `ink` outline + `mustard_light`/`ivory_hi` highlights must keep every silhouette crisp on both surfaces without needing a drop shadow.
6. **Silhouette & Grayscale Pair Check:** Convert all 6 icons to 100% black silhouettes and to grayscale at `32×32`:
   - `face_composure` (symmetrical upright shield) vs `face_abandon` (asymmetrical 3-tongue flame) must be 100% distinct without colour.
   - `target_single` (round crosshair + 1 dot) vs `target_all` (wide corner brackets + 3 dots) must be 100% distinct without colour.
7. **Consistent Up-Left Light (`315°`):** All 6 icons placed side-by-side at `128×128` show highlights on the upper-left and cel shadows on the lower-right.
8. **Plain SVG Hygiene (Mistral T151 Validator):** Valid XML, explicit `viewBox="0 0 128 128"`, no `<script>`, no external URLs/refs, no `<text>` elements left un-converted to paths, transparent background on PNG exports.

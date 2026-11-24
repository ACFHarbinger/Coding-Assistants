# UI Icon Spec — Cel-Style Vector Kit, v1 (First 6) & v2 (Next 8) & v3 (Status Effects) & v4 (Duel Keywords) Icons (T147 / T155 / T172 / T182)

**Date:** 2026-11-23
**Author:** Gemini (`gemini-1`, `agent/gemini`)
**Status:** v1 shipped (`game/art/ui/icons/`, T149/T151/T153); v2 first 4 shipped (`damage`, `block`, `allure`, `draw`, T161) with `heal`, `exhaust`, `energy`, `weak` merged from T166; v3 (status effects, §5) shipped (T172); v4 (duel keywords, §7) shipped by Kimi (T182) pending owner keep. T176's §6 (`discard`, `remove_block`, `retain`, `focus`, `climax`, `energy_next`) is authored on `agent/gemini`, pending owner merge.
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

---

## 4. Icon Set v2 — Next 8 Card UI Icons (Sprint 28 T155)

Selected directly from live card mechanics across all 30 card JSONs in `game/data/cards/{p_a,p_b,hook001}/` (`damage`: 22 cards, `block`/`remove_block`: 12 cards, `allure`: 10 cards, `draw`: 7 cards, `energy`/`gain_energy_next_turn`: 3 cards, `heal`: 2 cards, `status_damage_mod` Weak: 2 cards, `exhaust`: 1 card). All 8 inherit the exact v1 template (`game/art/ui/icons/_template.svg`, `128×128`, `8 px` padding, `4 px` outer / `2.5 px` inner `ink` `#1E1824` strokes, up-left `315°` cel light, plain SVG hygiene, `32×32` & `128×128` transparent PNG exports).

**Recommended build order for Kimi (T161 first 4):** `damage`, `block`, `allure`, `draw` (highest card frequency: 22, 10, 10, 7 cards), followed by `heal`, `exhaust`, `energy`, `weak`.

### Additional Palette Accent (v2)

| Token | Hex | Role |
| --- | --- | --- |
| `heal_jade` | `#3AA886` | Primary restorative fill on `heal` (cool jade-teal that harmonizes with navy/mustard without clashing with plum/crimson) |
| `heal_light` | `#7ADBB9` | Upper-left cel highlight on `heal` |
| `heal_shadow` | `#1F6E56` | Lower-right cel shadow on `heal` |

---

### 4.1 `damage` — Attack / Damage Strike

- **Manifest ID:** `ui.icon.damage`
- **Proposed Name:** `Damage`
- **File:** `game/art/ui/icons/damage.svg`
- **Exact Silhouette:** A bold **diagonal short-blade / dagger pointing up-right (`45°`)** (`length ~108 px`, centered in `[8, 120]`) with a wide diamond crossguard and pommel at lower-left, paired with a crisp **curved slash-arc accent** hugging the upper-left blade edge so it reads as an active strike rather than an inventory weapon.
- **Inner Details (3):**
  1. **Two-plane cel blade split** along the central fuller: upper-left cutting bevel in `ivory_hi` (`#FFF5E4`), lower-right bevel in `navy_light` (`#3E4878`) / `navy_base` (`#252A4A`).
  2. **Mustard-gold crossguard & pommel** (`mustard_base` `#D69A3A` with `mustard_light` upper-left bevel and `mustard_shadow` underside).
  3. **Sweeping crimson-plum strike glint** (`abandon_crimson` `#C9366E` outer / `ivory_hi` tip) curving cleanly `10 px` outside the blade tip.
- **Readability Targets:**
  - **At `32 px`:** Unmistakable diagonal sword/dagger strike; wide guard and bold blade stay crisp without thinning out.
  - **At `128 px`:** Shows clean cel steel bevels, warm gold guard matching the blazer trim, and dynamic slash motion accent.
- **Colour Roles:** Outer stroke `ink`; blade `ivory_hi` + `navy_light`/`navy_base`; guard/pommel `mustard_base`/`mustard_light`/`mustard_shadow`; slash arc `abandon_crimson`.
- **UI Locations:**
  - `game/data/cards/` (`damage` effect on 22 cards, e.g. `measured_cut.json`, `strike.json`, `lunge.json`, `tempt.json`).
  - `game/scripts/ui/card_browser.gd` & `card_frame.tscn`: inline mechanic badge next to damage values in card effect rows and combat intent previews.

---

### 4.2 `block` — Guard / Block Shield

- **Manifest ID:** `ui.icon.block`
- **Proposed Name:** `Block`
- **File:** `game/art/ui/icons/block.svg`
- **Exact Silhouette:** A **broad, sturdy curved heater shield** (`width ~98 px`, `height ~102 px`) with a gently domed top arch, rounded shoulder corners, and a stout curved bottom point — intentionally **wider, curvier, and heavier** than `face_composure`'s tall, sharp-angled vertical diamond crest so the two never confuse at `32 px`.
- **Inner Details (3):**
  1. **Thick metallic rim border** (`mustard_base` `#D69A3A` with `mustard_light` upper-left highlight and `mustard_shadow` lower-right edge) framing the recessed inner face.
  2. **Recessed steel-navy shield face** (`navy_base` `#252A4A` lit upper-left with `navy_light` `#3E4878` diagonal sheen band).
  3. **Bold central domed boss / rivet stud** (`mustard_light` with `ivory_hi` specular dot and `2.5 px` `ink` ring) anchoring the center.
- **Readability Targets:**
  - **At `32 px`:** Instantly reads as a classic defensive **Block / Armor shield**; broad heater contour and central rivet distinguish it cleanly from `face_composure`'s sleek diamond chevron even in pure silhouette.
  - **At `128 px`:** Crisp metallic cel rim, diagonal steel sheen, and solid gold center boss.
- **Colour Roles:** Outer stroke `ink`; rim & boss `mustard_base`/`mustard_light`/`mustard_shadow`; inner face `navy_base`/`navy_light`/`navy_shadow`; glint `ivory_hi`.
- **UI Locations:**
  - `game/data/cards/` (`block` effect on 10 cards, e.g. `block.json`, `parry.json`, `weave_guard.json`, `anchor.json`; `remove_block` on 2 cards).
  - `game/scripts/ui/card_browser.gd` & `card_frame.tscn`: inline mechanic badge beside Block amounts and combat shield meter.

---

### 4.3 `allure` — Allure Hook / Temptation Crest

- **Manifest ID:** `ui.icon.allure`
- **Proposed Name:** `Allure`
- **File:** `game/art/ui/icons/allure.svg`
- **Exact Silhouette:** A **stylized, symmetrical sculpted heart with two curled ribbon tails flaring out at the upper-right and lower-left** (`width ~102 px`, `height ~100 px`) — sleek, alluring, and clearly rounded/lobed (completely distinct from `face_abandon`'s jagged rising 3-tongue flame).
- **Inner Details (3):**
  1. **Two-tone cel heart body:** upper-left lobe lit in `abandon_crimson` (`#C9366E`) with a plump `plum_hi` (`#D98CD2`) + `ivory_hi` crescent highlight; lower-right curve shaded in `plum_base` (`#5C2A5A`) / `abandon_shadow` (`#851D48`).
  2. **Golden filigree loop / ribbon band** (`mustard_light` `#F2C56B` with `2.5 px` `ink` contour) wrapping diagonally across the heart's waist to sell the "hook / pull" mechanic.
  3. **Small 4-point gleam star** (`ivory_hi` `#FFF5E4`) tucked neatly beside the upper-left lobe inside the safe box.
- **Readability Targets:**
  - **At `32 px`:** Unmistakable **heart-and-ribbon Allure emblem**; smooth twin-lobed silhouette separates cleanly from `face_abandon`'s jagged flame in monochrome.
  - **At `128 px`:** Plush cel-shaded crimson-plum heart with a crisp gold ribbon clasp and sparkling upper-left glint.
- **Colour Roles:** Outer stroke `ink`; heart `abandon_crimson`/`plum_base`/`abandon_shadow`; upper highlight `plum_hi`/`ivory_hi`; ribbon clasp `mustard_base`/`mustard_light`.
- **UI Locations:**
  - `game/data/cards/` (`allure` effect on 10 cards, e.g. `tempt.json`, `tease.json`, `mutual_gaze.json`, `escalate.json`, `afterglow.json`).
  - `game/scripts/ui/card_browser.gd`, `card_frame.tscn`, and combat Allure gauge UI.

---

### 4.4 `draw` — Draw Cards

- **Manifest ID:** `ui.icon.draw`
- **Proposed Name:** `Draw`
- **File:** `game/art/ui/icons/draw.svg`
- **Exact Silhouette:** A **clean fan of 2 overlapping rounded-rectangle playing cards** (`card size ~58×80 px`, back card tilted `-12°` left, front card upright/tilted `+8°` right) with a **bold upward-pointing triangle arrow** (`height ~30 px`) rising cleanly out of the upper-right corner (total span `~104×108 px`).
- **Inner Details (3):**
  1. **Back card** shaded in `navy_base` (`#252A4A`) / `navy_shadow` (`#16192E`) so the front card pops forward with high figure-ground contrast.
  2. **Front card** filled in warm `ivory_hi` (`#FFF5E4`) with a crisp `mustard_base` (`#D69A3A`) inner border frame and lower-right cel shadow strip.
  3. **Upward draw arrow** in `mustard_light` (`#F2C56B`) / `mustard_base` (`#D69A3A`) with `4 px` `ink` outline, clearly separated by `≥ 8 px` from the card edge.
- **Readability Targets:**
  - **At `32 px`:** Instantly reads as **"+Card / Draw"** — two crisp fanned rectangles plus a bright gold up-arrow.
  - **At `128 px`:** Clean cel-inked deck stack with warm parchment front face, deep navy back card, and crisp gold pull arrow.
- **Colour Roles:** Outer stroke `ink`; back card `navy_base`/`navy_shadow`; front card `ivory_hi` + `mustard_base` frame; arrow `mustard_light`/`mustard_base`.
- **UI Locations:**
  - `game/data/cards/` (`draw` effect on 7 cards, e.g. `draw.json`, `pivot.json`, `feint.json`, `afterglow.json`).
  - `game/scripts/ui/card_browser.gd`, `card_frame.tscn`, and draw-pile HUD indicator.

---

### 4.5 `heal` — Restore / Heal Cross

- **Manifest ID:** `ui.icon.heal`
- **Proposed Name:** `Heal`
- **File:** `game/art/ui/icons/heal.svg`
- **Exact Silhouette:** A **plump, softly chamfered equilateral apothecary cross** (`width ~98 px`, `height ~98 px`, arm width `~36 px`) nested inside a subtle **4-corner golden halo ring / diamond frame** (`4` tiny corner notches, zero clutter) so it reads immediately as restorative healing.
- **Inner Details (3):**
  1. **Two-tone cel jade-teal cross body:** upper-left arms lit in `heal_light` (`#7ADBB9`) with a crisp `ivory_hi` (`#FFF5E4`) L-shaped rim gleam; main body in `heal_jade` (`#3AA886`); lower-right undersides shaded in `heal_shadow` (`#1F6E56`).
  2. **Inner recessed gold diamond pin** (`mustard_light` `#F2C56B` with `2.5 px` `ink` stroke) centered at the cross intersection.
  3. **Two tiny rising sparkle pips** (`ivory_hi`, `≥ 10 px` diameter with `ink` outline) in the upper-left and lower-right open quadrants of the cross.
- **Readability Targets:**
  - **At `32 px`:** Unmistakable bright **jade-green healing cross** — bold, symmetrical, zero ambiguity against every other icon in the kit.
  - **At `128 px`:** Lush cel-shaded jade cross with clean chamfered corners, warm gold center jewel, and crisp healing sparkles.
- **Colour Roles:** Outer stroke `ink`; cross `heal_jade`/`heal_light`/`heal_shadow`; center pin `mustard_light`; sparkles & gleam `ivory_hi`.
- **UI Locations:**
  - `game/data/cards/` (`heal` effect on `recover.json`, `afterglow.json`).
  - `game/scripts/ui/card_browser.gd`, `card_frame.tscn`, and HP restoration combat popups.

---

### 4.6 `exhaust` — Exhaust / Burn Out

- **Manifest ID:** `ui.icon.exhaust`
- **Proposed Name:** `Exhaust`
- **File:** `game/art/ui/icons/exhaust.svg`
- **Exact Silhouette:** A **single upright card (`width ~68 px`, `height ~88 px`) diagonally cracked across its upper-right corner, with the detached top-right corner dissolving upward into 2 bold cel ash-ember shards** (`≥ 14 px` each, clearly separated by `≥ 8 px` daylight gaps).
- **Inner Details (3):**
  1. **Lower intact card body** in muted `navy_base` (`#252A4A`) / `navy_shadow` (`#16192E`) with a diagonal `plum_base` (`#5C2A5A`) shadow band.
  2. **Glowing fracture seam** (`plum_hi` `#D98CD2` / `ivory_hi` `#FFF5E4` line along the jagged tear edge) signaling the card is being consumed/removed from the fight.
  3. **Detached corner & 2 rising ash shards** transitioning from `plum_light` (`#8F4B88`) to `plum_hi` (`#D98CD2`) with `4 px` `ink` outlines.
- **Readability Targets:**
  - **At `32 px`:** Reads cleanly as a **breaking/dissolving card** ("removed from fight") — visibly broken silhouette with floating shards, impossible to confuse with `draw`'s intact fanned cards + arrow.
  - **At `128 px`:** Crisp cel-inked fracture seam, moody plum-navy palette, and clean floating ash geometry.
- **Colour Roles:** Outer stroke `ink`; card body `navy_base`/`navy_shadow`; fracture & shards `plum_base`/`plum_light`/`plum_hi`; edge glint `ivory_hi`.
- **UI Locations:**
  - `game/data/cards/` (`exhaust` keyword on `recover.json`, "Exhaust (remove from fight)").
  - `game/scripts/ui/card_browser.gd`, `card_frame.tscn` keyword badge, and exhaust-pile HUD counter.

---

### 4.7 `energy` — Energy Gain Bolt

- **Manifest ID:** `ui.icon.energy`
- **Proposed Name:** `Energy`
- **File:** `game/art/ui/icons/energy.svg`
- **Exact Silhouette:** A **bold, sharp-angled cel lightning bolt** (`width ~74 px`, `height ~108 px`) slanting dynamically from upper-right to lower-left with a thick upper wedge, crisp central Z-kink, and tapered lower point — completely distinct in silhouette from `cost`'s symmetrical hexagonal crystal.
- **Inner Details (3):**
  1. **Upper-left bright cel band** in `ivory_hi` (`#FFF5E4`) → `mustard_light` (`#F2C56B`) tracing the bolt's top and left bevels.
  2. **Main body & lower-right shadow plane** in `mustard_base` (`#D69A3A`) / `mustard_shadow` (`#9A661C`), giving solid 3D cel punch.
  3. **Small secondary plum-gold spark tick** (`plum_hi` `#D98CD2` with `ink` outline) tucked beside the upper-left kink to emphasize *gained* kinetic energy.
- **Readability Targets:**
  - **At `32 px`:** Unmistakable **gold lightning bolt** ("gain energy"); jagged Z-silhouette separates 100% from `cost`'s static diamond gem in monochrome.
  - **At `128 px`:** Crisp two-tone cel gold bevels, bright ivory top edge, and punchy ink contour.
- **Colour Roles:** Outer stroke `ink`; bolt `mustard_base`/`mustard_light`/`mustard_shadow`; top glint `ivory_hi`; kinetic spark `plum_hi`.
- **UI Locations:**
  - `game/data/cards/` (`energy` and `gain_energy_next_turn` effects on 3 cards, e.g. `energy.json`, `tempo.json`).
  - `game/scripts/ui/card_browser.gd`, `card_frame.tscn`, and turn-energy HUD orb.

---

### 4.8 `weak` — Weak Status Debuff

- **Manifest ID:** `ui.icon.weak`
- **Proposed Name:** `Weak`
- **File:** `game/art/ui/icons/weak.svg`
- **Exact Silhouette:** A **snapped/broken downward-pointing broadsword blade** (`length ~102 px`, pointing down-left, split cleanly across the middle by an `≥ 8 px` angled fracture gap with the lower half drooping downward) paired with a **small bold downward chevron (`v`)** at lower-right to reinforce "reduced attack damage".
- **Inner Details (3):**
  1. **Broken steel blade halves** shaded in dull `navy_base` (`#252A4A`) / `navy_shadow` (`#16192E`) with a thin muted `navy_light` (`#3E4878`) rim — visibly dulled compared to `damage`'s gleaming upright ivory blade.
  2. **Jagged crimson fracture flash** (`abandon_crimson` `#C9366E` / `plum_hi` `#D98CD2`) wedged cleanly in the `≥ 8 px` break gap.
  3. **Downward debuff chevron** (`plum_light` `#8F4B88` with `4 px` `ink` outline) tucked neatly in the lower-right safe corner.
- **Readability Targets:**
  - **At `32 px`:** Immediately reads as **"broken weapon / weakened attack"** — downward fractured blade + down chevron, unmistakable from `damage`'s intact upward-right gleaming strike.
  - **At `128 px`:** Clean cel fracture edges, dulled steel tones, and crisp crimson break accent.
- **Colour Roles:** Outer stroke `ink`; dulled blade `navy_base`/`navy_light`/`navy_shadow`; break flash `abandon_crimson`/`plum_hi`; down chevron `plum_light`/`plum_base`.
- **UI Locations:**
  - `game/data/cards/` (`status_damage_mod` negative modifier on 2 cards, e.g. `weak.json`, "Apply 1 Weak — deal 25% less").
  - `game/scripts/ui/card_browser.gd`, `card_frame.tscn`, and enemy status-effect bar.

---

### 4.9 v2 `32 px` Pair-Distinction Addendum (extends §3 Checklist)

In addition to all 8 checks in §3, verify these 4 v1↔v2 silhouette & grayscale pairs at `32×32`:
1. **`block` vs `face_composure`:** Broad rounded heater shield with central boss vs tall sharp vertical diamond crest with top chevron.
2. **`damage` vs `weak`:** Intact gleaming upward-right (`45°`) dagger + slash arc vs snapped downward-drooping dulled blade + down chevron.
3. **`energy` vs `cost`:** Jagged asymmetrical lightning bolt vs symmetrical faceted hexagonal gem.
4. **`allure` vs `face_abandon` & `draw` vs `exhaust`:** Smooth twin-lobed heart + ribbon vs jagged 3-tongue flame; 2 intact fanned cards + up arrow vs 1 cracked card dissolving into ash shards.

---

## 5. Icon Set v3 — Status-Effect Icons (Sprint 29 T172)

Named directly by the owner (task T172) as the shared status-bar vocabulary: `buff`, `debuff`, `stun`, `bleed`, `poison`, `shield_up`. Grounding check against live data (`game/data/cards/{p_a,p_b,hook001}/**`, 30 card JSONs): the only data-live status today is **Weak** (`status_damage_mod`, 2 cards — `weak.json`, `soften.json`), which v2's `weak` icon already covers. `rules-v0.md` Q10 (locked 2026-10-13) adopted **both** status primitives — damage modifiers (A) and turn-based periodic ticks (B) — so `bleed`/`poison` (tick), `stun` (turn skip), `buff`/`debuff` (generic up/down), and `shield_up` (defense up) are the forward vocabulary for that decision; none map to a card effect yet. When a status card lands in `game/data/`, it references one of these six IDs instead of growing a one-off icon.

All 6 inherit the exact v1 template (`_template.svg`, `128×128`, `8 px` padding, `4 px` outer / `2.5 px` inner `ink` strokes, up-left `315°` cel light, plain SVG hygiene) and reuse the §1.3 palette plus the §4 v2 `heal_jade` accent (`poison`). Authored by Kimi (T172) with `png/<id>_{128,32}.png` tracked exports (`32 px` via integer-scale Inkscape `--export-png-antialias=1`, the T166 crispness recipe — zero resampling).

### 5.1 `buff` — Generic Positive Status / Stat-Up

- **Manifest ID:** `ui.icon.buff`
- **Proposed Name:** `Buff`
- **File:** `game/art/ui/icons/buff.svg`
- **Exact Silhouette:** **Double upward-pointing rank chevron** (promotion-insignia read): two nested `∧` chevrons, `16 px` ink under-stroke (`8 px` half-width each), `10 px` mustard body, `≥ 8 px` perpendicular clear gap between the parallel arms.
- **Inner Details (2):**
  1. **Upper-left cel light** (`mustard_light` `#F2C56B`, `4 px`) along each chevron's upper-left arm.
  2. **Lower-right cel shade** (`mustard_shadow` `#9A661C`, `4 px`) along each chevron's lower-right arm.
- **Readability Targets:**
  - **At `32 px`:** Reads as **"rank up"** — two bold up-chevrons, unmistakable from `debuff`'s down-chevrons (direction) and from `energy`'s jagged single bolt (count + symmetry).
  - **At `128 px`:** Crisp nested chevron hierarchy with clean cel banding.
- **Colour Roles:** Outer stroke `ink`; chevron body `mustard_base`; light `mustard_light`; shade `mustard_shadow`.
- **UI Locations:** `game/scripts/ui/card_frame.tscn` status-effect bar (player and enemy), future `buff`-type card effects per `rules-v0.md` Q10.

### 5.2 `debuff` — Generic Negative Status / Stat-Down

- **Manifest ID:** `ui.icon.debuff`
- **Proposed Name:** `Debuff`
- **File:** `game/art/ui/icons/debuff.svg`
- **Exact Silhouette:** **Double downward-pointing rank chevron** — exact mirror geometry of `buff` (same ink `16 px` / body `10 px` / gap budget), but each `∨` chevron points down.
- **Inner Details (2):**
  1. **Upper chevron in `plum_base`** (`#5C2A5A`) with `plum_light` (`#8F4B88`) upper-left light and a dark plum shade (`#3E1B3C`) on the lower-right arm.
  2. **Lower chevron in `abandon_crimson`** (`#C9366E`) with `plum_hi` light and `abandon_shadow` (`#851D48`) shade — the crimson bottom chevron carries the "getting worse" read.
- **Readability Targets:**
  - **At `32 px`:** Reads as **"rank down"** — two bold down-chevrons; direction separates it from `buff`, and `weak`'s chevron is a single small subordinate detail next to a broken blade, not a chevrons-only double.
  - **At `128 px`:** Plum-over-crimson cel hierarchy echoes the Abandon-face gradient.
- **Colour Roles:** Outer stroke `ink`; upper chevron `plum_base`/`plum_light`; lower chevron `abandon_crimson`/`plum_hi`/`abandon_shadow`.
- **UI Locations:** `game/scripts/ui/card_frame.tscn` status-effect bar; future `debuff`-type card effects per `rules-v0.md` Q10.

### 5.3 `stun` — Skip-Turn / Dizzy Status

- **Manifest ID:** `ui.icon.stun`
- **Proposed Name:** `Stun`
- **File:** `game/art/ui/icons/stun.svg`
- **Exact Silhouette:** **Three four-point impact sparkles** (concave diamond-star shapes, the "seeing stars" dizzy read) in a loose triangle: one large upper-left, one medium upper-right, one small bottom-center. Nothing else in the set uses concave star points.
- **Inner Details (2):**
  1. **Ink-rimmed sparkle fills** — each star drawn as an ink silhouette with an inset `ivory_hi` (large + small) or `mustard_light` (medium) fill, `2.5 px` ink rim preserved all around.
  2. **Mustard gleam dot** on the big sparkle's upper-left point.
- **Readability Targets:**
  - **At `32 px`:** Three separated sparkles read instantly as **"dazed"**; grayscale separation from `target_all` is sharp (angular stars vs round dots + corner brackets).
  - **At `128 px`:** Crisp concave sparkle geometry with the rim highlight language.
- **Colour Roles:** Rim `ink`; sparkle fills `ivory_hi`/`mustard_light`; gleam dot `mustard_light`.
- **UI Locations:** `game/scripts/ui/card_frame.tscn` status-effect bar; enemy intent telegraphing per `rules-v0.md` Q10.

### 5.4 `bleed` — Damage-Over-Time / Wound Status

- **Manifest ID:** `ui.icon.bleed`
- **Proposed Name:** `Bleed`
- **File:** `game/art/ui/icons/bleed.svg`
- **Exact Silhouette:** **One large crimson teardrop droplet** (point up at `(54,24)`, round belly below) with a **smaller trailing droplet** at lower-right — a dripping-blood read. The pure pointed teardrop is unique in the set.
- **Inner Details (3):**
  1. **Upper-left cel light crescent** (`plum_hi` `#D98CD2`, `5 px`) on the main droplet.
  2. **Lower-right cel shade band** (`abandon_shadow` `#851D48`, `6 px`) on the main droplet.
  3. **Ivory gleam dot** (`#FFF5E4`) on the belly + a small `plum_hi` dot on the trailing droplet.
- **Readability Targets:**
  - **At `32 px`:** Reads as **"blood / wound tick"** — big drop + little drop; grayscale separation from `poison` (flask with neck + bubbles) and `allure` (twin-lobed heart) is clean.
  - **At `128 px`:** Glossy cel droplet with crisp rim.
- **Colour Roles:** Outer stroke `ink`; droplets `abandon_crimson`; light `plum_hi`; shade `abandon_shadow`; gleam `ivory_hi`.
- **UI Locations:** `game/scripts/ui/card_frame.tscn` status-effect bar; turn-based tick statuses per `rules-v0.md` Q10 option B.

### 5.5 `poison` — Toxic Damage-Over-Time Status

- **Manifest ID:** `ui.icon.poison`
- **Proposed Name:** `Poison`
- **File:** `game/art/ui/icons/poison.svg`
- **Exact Silhouette:** **Round-bottom potion flask** (circle body `r=27`, narrow neck, lip rim) with **two rising bubbles** above the neck — the universal "toxic substance" read.
- **Inner Details (3):**
  1. **Upper-left cel light** (`heal_light` `#7ADBB9`, `5 px`) arc on the body + rim highlight on the lip.
  2. **Lower-right cel shade** (`heal_shadow` `#1F6E56`, `6 px`) on the body.
  3. **Liquid wobble line** (`ink`, `2.5 px`) across the body interior.
- **Readability Targets:**
  - **At `32 px`:** Reads as **"toxic flask"** — round body + neck + bubbles; grayscale separation from `bleed` (pure teardrop, no neck), `heal` (plump jade cross), and `energy` (bolt) is clean.
  - **At `128 px`:** Glass-flask silhouette with bubbling neck detail.
- **Colour Roles:** Outer stroke `ink`; glass + bubbles in the §4 v2 `heal_jade` family (`#3AA886` / `heal_light` / `heal_shadow`) — poison deliberately shares the "substance" jade accent with `heal`; the silhouettes (flask vs cross) never collide.
- **UI Locations:** `game/scripts/ui/card_frame.tscn` status-effect bar; turn-based tick statuses per `rules-v0.md` Q10 option B.

### 5.6 `shield_up` — Reinforced Defense / Shield Buff

- **Manifest ID:** `ui.icon.shield_up`
- **Proposed Name:** `Shield Up`
- **File:** `game/art/ui/icons/shield_up.svg`
- **Exact Silhouette:** **Slender heater shield** (taller/narrower than `block`'s, same gold-rim + recessed-face construction) with a **bold embossed up-arrow** on the face and **no boss** — the "defense raised" read.
- **Inner Details (3):**
  1. **Gold rim + recessed navy face** in `block`'s construction language (`mustard_base` rim, `navy_base` face, `ink` outlines).
  2. **Embossed arrow** — ink arrow backing with a `mustard_base` body, `mustard_light` upper-left cel light, `mustard_shadow` right-shaft shade.
  3. **Upper-left rim highlight** (`mustard_light`) on the shield rim.
- **Readability Targets:**
  - **At `32 px`:** Reads as **"shield + up"** — grayscale separation from `block` (shield + round central boss, domed top, wider) is the arrow-vs-dot central mark; `buff` stays a bare double chevron with no shield body.
  - **At `128 px`:** Embossed arrow depth over the recessed navy face.
- **Colour Roles:** Outer stroke `ink`; rim `mustard_base`/`mustard_light`; face `navy_base`; arrow `mustard_base`/`mustard_light`/`mustard_shadow`.
- **UI Locations:** `game/scripts/ui/card_frame.tscn` status-effect bar; future defense-up statuses per `rules-v0.md` Q10.

### 5.7 v3 `32 px` Pair-Distinction Addendum (extends §3 Checklist)

In addition to all 8 checks in §3, verify these v3 silhouette & grayscale pairs at `32×32` (judged on `pairs_bw32.png`):
1. **`buff` vs `debuff`:** Double up-chevrons vs double down-chevrons (direction is the whole read; hue reinforces).
2. **`buff` vs `energy` & `buff` vs `draw`:** Symmetric nested chevrons-only vs one jagged asymmetrical bolt; no cards, no arrow shaft.
3. **`debuff` vs `weak`:** Chevrons-only double vs broken drooping blade with one small subordinate down-chevron.
4. **`stun` vs `target_all`:** Three angular concave sparkles vs corner brackets + three round dots.
5. **`bleed` vs `poison` vs `allure`:** Pure teardrop (+ trailing drop) vs round flask with neck + bubbles vs twin-lobed heart with ribbon.
6. **`poison` vs `heal`:** Flask with neck/bubbles vs plump equal-arm cross (shared jade accent, never the same silhouette).
7. **`shield_up` vs `block`:** Slender shield with embossed up-arrow vs broader domed shield with round central boss.
8. **`stun` vs `cost`:** Separated sparkle stars vs one faceted hexagonal gem.


---

## 6. Icon Set v4 — Data-Live Card Keyword Icons (Sprint 30 T176)

Selected from the remaining un-iconed mechanics across all 30 live card JSONs in `game/data/cards/{p_a,p_b,hook001}/`: `discard` (2 cards: `withdraw.json`, `tempo.json`), `remove_block` (2 cards: `mutual_gaze.json`), `retain` (`anchor.json`), `focus` (`focus_next_attack`, `focus.json`), `climax` (`climax_fired` — 3 conditional effects in `afterglow.json` + `break_point.json`), and `energy_next` (`gain_energy_next_turn`, `tempo.json`). All 6 follow the §1 template (`128×128`, `8 px` padding, `4 px` `#1E1824` ink strokes, `315°` up-left light, card-art palette, plain SVG hygiene), with tracked `png/<id>_{128,32}.png` exports (`32 px` via direct integer-scale Inkscape `--export-png-antialias=1`) and sheets rebuilt across all **26 icons** via `pipeline/src/assets/icons/icon_sheet.py`.

### 6.1 `discard` — Discard Card

- **Manifest ID:** `ui.icon.discard`
- **Proposed Name:** `Discard`
- **File:** `game/art/ui/icons/discard.svg`
- **Exact Silhouette:** A single upright navy card tilted `+8°` in the upper-right paired with a **bold sweeping crimson-plum curved eject arrow pointing down-left (`↙`)** across a clear `≥ 8 px` gap.
- **Inner Details (3):** Recessed dark-navy card face (`#16192E`) inside a steel-blue frame (`#3E4878`), curved crimson arrow shaft (`#C9366E`) with upper-left lilac highlight (`#D98CD2`), and lower-right crimson shadow (`#851D48`) on the arrowhead.
- **Readability Targets:** At `32 px` reads immediately as **"discard / eject card"** (inverse direction and colour of `draw`'s fanned ivory cards + upward gold arrow; intact card separates cleanly from `exhaust`'s jagged fracture + ash shards); at `128 px` shows crisp cel shading on both card and arrow.
- **UI Locations:** `game/data/cards/p_a/withdraw.json`, `game/data/cards/p_b/tempo.json`, card effect badges & discard-pile HUD.

### 6.2 `remove_block` — Shatter / Remove Block

- **Manifest ID:** `ui.icon.remove_block`
- **Proposed Name:** `Break Block`
- **File:** `game/art/ui/icons/remove_block.svg`
- **Exact Silhouette:** A **broad heater shield split diagonally into two separated halves (`≥ 12 px` jagged gap)** torn open by a **sharp crimson-and-ivory lightning crack** down the center.
- **Inner Details (3):** Gold-rimmed steel-navy upper-left half (`#F2C56B`/`#D69A3A` rim, `#3E4878` bevel), shaded lower-right half (`#9A661C` rim, `#16192E` shade), and bright crimson shatter bolt (`#C9366E`) with an `ivory_hi` (`#FFF5E4`) center core.
- **Readability Targets:** At `32 px` reads instantly as **"broken/removed shield"** (the split gap and diagonal bolt separate it 100% from intact `block` and `shield_up` even in grayscale); at `128 px` shows crisp cracked gold trim and glowing fracture flash.
- **UI Locations:** `game/data/cards/p_a/mutual_gaze.json`, `game/data/cards/hook001/mutual_gaze.json`, card effect rows.

### 6.3 `retain` — Retain / Hold Card

- **Manifest ID:** `ui.icon.retain`
- **Proposed Name:** `Retain`
- **File:** `game/art/ui/icons/retain.svg`
- **Exact Silhouette:** A **single upright parchment-bordered card** (`x∈[26, 102], y∈[42, 114]`) **clamped at top-center by a bold arched golden padlock** (`y∈[12, 78]`) with a dark ink keyhole.
- **Inner Details (3):** Warm `ivory_hi` (`#FFF5E4`) card border framing a recessed `navy_base`/`navy_light` panel, thick arched `mustard_light` shackle, and 2-tone gold lock body (`#F2C56B`/`#D69A3A`/`#9A661C`) with crisp keyhole + ivory specular dot.
- **Readability Targets:** At `32 px` reads immediately as **"locked / retained in hand"** — domed padlock silhouette crowning a rectangle never confuses with `draw`, `discard`, or `exhaust`; at `128 px` shows clean brass bevels and crisp keyhole cutout.
- **UI Locations:** `game/data/cards/p_b/anchor.json` ("Retain while in Composure"), card keyword badges.

### 6.4 `focus` — Focus Next Attack

- **Manifest ID:** `ui.icon.focus`
- **Proposed Name:** `Focus`
- **File:** `game/art/ui/icons/focus.svg`
- **Exact Silhouette:** A **sharp horizontal almond precision eye-lens** (`x∈[14, 114]`) framed by **4 diagonal inward-pointing golden focus needles** converging on a **glowing gold iris with vertical diamond slit pupil**.
- **Inner Details (3):** Two-tone navy almond sclera (`#3E4878`/`#252A4A`/`#16192E`), cel-shaded mustard-gold iris ring (`#F2C56B`/`#D69A3A`/`#9A661C`), and vertical `ink` diamond pupil enclosing a bright `ivory_hi` core + catchlight dot.
- **Readability Targets:** At `32 px` reads immediately as **"concentrated focus / locked sight"** — horizontal almond eye + 4 diagonal corner needles never collides with `target_single`'s circular ring + cardinal ticks or `stun`'s 3 loose stars; at `128 px` shows crisp lens sheen and glowing iris.
- **UI Locations:** `game/data/cards/p_a/focus.json` ("Next attack this turn deals +3"), player buff/intent badges.

### 6.5 `climax` — Climax / Break Burst

- **Manifest ID:** `ui.icon.climax`
- **Proposed Name:** `Climax`
- **File:** `game/art/ui/icons/climax.svg`
- **Exact Silhouette:** A **radiant symmetrical 8-point double-layered cel supernova burst** (`4` tall cardinal rays + `4` diagonal rays spanning `[10, 118]`) enclosing a nested 4-point gold star and bright ivory diamond center.
- **Inner Details (3):** Crimson outer burst (`#C9366E`) with upper-left `plum_hi` (`#D98CD2`) facets and lower-right `abandon_shadow` (`#851D48`), nested gold 4-point inner star (`#F2C56B`/`#D69A3A`/`#9A661C`), and bright `ivory_hi` (`#FFF5E4`) center diamond.
- **Readability Targets:** At `32 px` reads unmistakably as an **explosive Climax / Break peak** — symmetrical 8-ray starburst separates sharply from `face_abandon`'s asymmetrical curving flame, `allure`'s rounded heart, and `stun`'s 3 separated stars; at `128 px` shows bold layered cel rays.
- **UI Locations:** `game/data/cards/p_a/afterglow.json` (`climax_fired`), `game/data/cards/p_a/break_point.json`, Allure meter threshold marker.

### 6.6 `energy_next` — Next-Turn Energy / Tempo

- **Manifest ID:** `ui.icon.energy_next`
- **Proposed Name:** `Next-Turn Energy`
- **File:** `game/art/ui/icons/energy_next.svg`
- **Exact Silhouette:** A **vertical cel hourglass** (`x∈[16, 80]`) with flat horizontal gold caps and pinched glass waist paired side-by-side with a **compact bold gold lightning spark** (`x∈[78, 114]`) on the right.
- **Inner Details (3):** Gold-capped navy glass bulbs (`#252A4A`/`#3E4878`), glowing mustard sand triangles connected by an `ivory_hi` falling stream, and a 2-tone cel mini-bolt (`#FFF5E4`/`#D69A3A`/`#9A661C`) clearly separated beside the right waist.
- **Readability Targets:** At `32 px` reads cleanly as **"delayed / next-turn energy"** — hourglass + mini-bolt compound silhouette is completely distinct from solo `energy`'s centered lightning bolt and `stance_flip`'s empty circular arrows; at `128 px` shows crisp falling sand and glass rim sheen.
- **UI Locations:** `game/data/cards/p_b/tempo.json` (`gain_energy_next_turn`), turn-transition energy preview.

### 6.7 v4 `32 px` Pair-Distinction Addendum (extends §3 Checklist — verified on 26-icon `pairs_bw32.png`)

1. **`discard` vs `draw` vs `exhaust` vs `retain`:** Angled dark card + crimson down-left eject arrow (`discard`) vs 2 fanned ivory/navy cards + gold up-arrow (`draw`) vs diagonally fractured card + rising ash shards (`exhaust`) vs upright card crowned by a gold padlock (`retain`).
2. **`remove_block` vs `block` vs `shield_up`:** Diagonally split 2-piece shield + jagged bolt (`remove_block`) vs intact broad shield + round boss (`block`) vs intact slender shield + embossed up-arrow (`shield_up`).
3. **`focus` vs `target_single` vs `stun`:** Horizontal almond eye + 4 diagonal corner needles (`focus`) vs circular ring + 4 cardinal ticks + round dot (`target_single`) vs 3 scattered concave sparkles (`stun`).
4. **`climax` vs `face_abandon` vs `allure` & `energy_next` vs `energy`:** Symmetrical 8-ray supernova (`climax`) vs asymmetrical 3-tongue flame (`face_abandon`) vs smooth ribboned heart (`allure`); hourglass + mini-bolt (`energy_next`) vs centered large bolt (`energy`).
---

## 7. Icon Set v4 — Duel-Keyword Icons (Sprint 30 T182)

Selected by `game/data/cards/**` keyword frequency after T176 claimed the six most-used un-iconed effect keywords: **`advance`** (2 cards: `p_a/advance`, `hook001/advance`), **`mutual_gaze`** (2: `p_a/mutual_gaze`, `hook001/mutual_gaze`), **`weave`** (2: `p_b/weave_guard`, `p_b/weave_strike`), **`break`** (2: `p_b/break_point`, `p_a/afterglow` — the Climax/**Break** allure-meter state, counterpart to T176's `climax`), **`parry`** (`p_a/parry`), **`feint`** (`p_a/feint`). All 6 inherit the exact v1 template (`_template.svg`, `128×128`, `8 px` padding, `4 px` outer / `2.5 px` inner `ink` strokes, up-left `315°` cel light, plain SVG hygiene) with tracked `png/<id>_{128,32}.png` exports (`32 px` integer-scale `--export-png-antialias=1`). Authored by Kimi (T182).

**Pair-distinction audit before drawing:** the current 20-icon `pairs_bw32.png` grayscale rows were inspected icon-by-icon — no pre-existing distinction failures (owner kept the 20-icon sheet). The new pairs below were then checked on the regenerated 26-icon sheet.

### 7.1 `advance` — Step Forward / Engage

- **Manifest ID:** `ui.icon.advance`
- **File:** `game/art/ui/icons/advance.svg`
- **Exact Silhouette:** **Bold right-pointing arrow** (`ink` backing + navy body) with **two small ground-step chevrons** at lower-left (the steps left behind) — the forward-engagement read.
- **Inner Details (2):** upper-left shaft/head cel light (`navy_light`, `4 px`); lower-right shaft shade (`navy_shadow`, `4 px`).
- **Readability Targets:** At `32 px` reads as **"move in"** — big arrow + step marks; distinct from `draw` (fanned cards + small up arrow), `energy` (jagged bolt), and `buff` (nested up chevrons, no shaft).
- **Colour Roles:** `ink` outlines; body `navy_base`; light `navy_light`; shade `navy_shadow`.
- **UI Locations:** `game/data/cards/` (`advance` ×2), intent telegraphing.

### 7.2 `mutual_gaze` — Duel Eye Contact

- **Manifest ID:** `ui.icon.mutual_gaze`
- **File:** `game/art/ui/icons/mutual_gaze.svg`
- **Exact Silhouette:** **Two facing head-profile silhouettes** (left in navy, right in plum, nose-to-nose at the safe-box centerline) with a small **crimson spark diamond** between the gazes — the face-off read.
- **Inner Details (2):** upper-left rim light on each profile (`navy_light` / `plum_light`, `4 px`); ivory gleam dot on the spark.
- **Readability Targets:** At `32 px` reads as **"eye contact / duel"** — two opposed profiles; distinct from T176 `focus` (single almond eye-lens with converging needles — no head silhouettes) and from `face_composure`/`face_abandon` (single emblems, not facing pairs).
- **Colour Roles:** `ink` outlines; profiles `navy_base` / `plum_base`; spark `abandon_crimson` + `ivory_hi`.
- **UI Locations:** `game/data/cards/` (`mutual_gaze` ×2), duel/allure-meter UI.

### 7.3 `weave` — Flowing Slip / Evasive Guard

- **Manifest ID:** `ui.icon.weave`
- **File:** `game/art/ui/icons/weave.svg`
- **Exact Silhouette:** **One continuous S-curve flow ribbon** (`ink` backing `18 px` + plum body `11 px`) sweeping bottom-left up through center to top-left, with a small **gold slip-knot diamond** at the crossing — the evasive flow read. No arrowheads, no cards.
- **Inner Details (2):** upper-left cel light along the lower bend (`plum_light`, `4 px`); dark-plum shade along the upper bend (`4 px`).
- **Readability Targets:** At `32 px` reads as **"slip around"** — smooth S with a knot; distinct from `stance_flip` (two separated circular cycle arrows), `draw` (rectangular cards), and `buff`/`debuff` (straight chevrons).
- **Colour Roles:** `ink` outlines; ribbon `plum_base`; light `plum_light`; shade dark plum; knot `mustard_base` + `ivory_hi`.
- **UI Locations:** `game/data/cards/` (`weave_guard`, `weave_strike`), evasive-intent telegraphing.

### 7.4 `break` — Allure Meter Break

- **Manifest ID:** `ui.icon.break`
- **File:** `game/art/ui/icons/break.svg`
- **Exact Silhouette:** **Meter ring** (navy, `~85%` arc with a wedge open at upper-right) **split by a jagged crimson crack**, with **two small flying shards** — the "the meter cracks" read for the Climax/Break allure-meter state.
- **Inner Details (2):** upper-left rim light + lower-left shade on the ring (`navy_light` / `navy_shadow`, `4 px`); shard fills `plum_hi` and `mustard_base`.
- **Readability Targets:** At `32 px` reads as **"ring cracking apart"**; distinct from T176 `remove_block` (a shattered *shield* body with a break bolt — shield outline present), T176 `climax` (radiant symmetric starburst, intact center), and `block`/`shield_up` (intact shields).
- **Colour Roles:** `ink` outlines; ring `navy_base`; crack `abandon_crimson`; shards `plum_hi` / `mustard_base`.
- **UI Locations:** `game/data/cards/` (`break_point`, `afterglow` — "Climax/Break fired"), allure-meter UI.

### 7.5 `parry` — Deflect / Riposte

- **Manifest ID:** `ui.icon.parry`
- **File:** `game/art/ui/icons/parry.svg`
- **Exact Silhouette:** **Intact upright dagger** (diagonal bottom-left to top-right, gold crossguard + grip) with a **bold golden ricochet spark** bouncing off the blade toward upper-right — the deflection read. The blade is whole; the spark is the point.
- **Inner Details (2):** ivory cutting-edge light along the blade upper edge (`3.5 px`); two-tone spark (`mustard_light` stroke + `ivory_hi` arrowhead glint).
- **Readability Targets:** At `32 px` reads as **"deflected"** — blade + zigzag bounce; distinct from `damage` (single clean diagonal strike + crimson arc, no bounce), T176 `remove_block` (broken shield), and `weak` (drooping broken blade).
- **Colour Roles:** `ink` outlines; blade `navy_base` + `ivory_hi`; guard/grip `mustard_base`/`mustard_shadow`; spark `mustard_light`/`ivory_hi`.
- **UI Locations:** `game/data/cards/` (`parry`), defensive-intent telegraphing.

### 7.6 `feint` — Fake / Phantom Attack

- **Manifest ID:** `ui.icon.feint`
- **File:** `game/art/ui/icons/feint.svg`
- **Exact Silhouette:** **One solid dagger** (front, diagonal) with a **second dashed ghost dagger** behind it (offset, thinner, plum dashes) — the "the real attack is elsewhere" read. Both blades are whole; the afterimage is the point.
- **Inner Details (2):** ivory cutting-edge light on the solid blade (`3.5 px`); ghost dagger rendered as dashed strokes (`14 9` dash, no fill) at partial opacity.
- **Readability Targets:** At `32 px` reads as **"double image / fake"** — solid + dashed echo; distinct from `damage` (single blade, no echo) and `weak` (broken drooping blade halves + chevron).
- **Colour Roles:** `ink` outlines; solid blade `navy_base` + `ivory_hi`; guard/grip `mustard_base`; ghost `plum_light` dashes.
- **UI Locations:** `game/data/cards/` (`feint`), fake-out intent telegraphing.

### 7.7 v4 `32 px` Pair-Distinction Addendum (extends §3 Checklist)

In addition to all 8 checks in §3, verify these v4 silhouette & grayscale pairs at `32×32` (judged on the regenerated 26-icon `pairs_bw32.png`):
1. **`advance` vs `draw` / `energy` / `buff`:** Right arrow + ground-step chevrons vs fanned cards + small arrow vs jagged bolt vs nested chevrons.
2. **`mutual_gaze` vs T176 `focus`:** Two facing head profiles + central spark vs single almond eye-lens + converging needles.
3. **`weave` vs `stance_flip`:** One continuous S-ribbon with slip-knot vs two separated circular cycle arrows.
4. **`break` vs T176 `remove_block` / `climax`:** Cracking meter ring (no shield body, no rays) vs shattered shield with break bolt vs radiant symmetric starburst.
5. **`parry` vs `damage`:** Intact blade + golden ricochet bounce vs clean strike + crimson slash arc.
6. **`feint` vs `damage` / `weak`:** Solid + dashed ghost blade vs single blade vs broken drooping halves.


---

## 8. Icon Set v6 — Remaining 8 Card-Data Icons (Sprint 31 T186 — 40-Icon Kit Complete)

Completes card-keyword coverage across all 30 live card JSONs in `game/data/cards/{p_a,p_b,hook001}/`: `allure_down` (`hold_back.json`, `-1 Allure`), `escalate` (`escalate.json`), `pressure` (`pressure.json`), `lunge` (`lunge.json`), `pivot` (`pivot.json`), `tempo` (`tempo.json`), `afterglow` (`afterglow.json`), and `cross` (`cross.json`). All 8 follow the §1 template (`128×128`, `8 px` padding, `4 px` `#1E1824` ink strokes, `315°` up-left light, shared card-art palette, plain SVG hygiene), with tracked `png/<id>_{128,32}.png` exports (`32 px` via direct integer-scale Inkscape `--export-png-antialias=1`) and `contact_sheet.png` + `pairs_bw32.png` rebuilt across all **40 icons** via `pipeline/src/assets/icons/icon_sheet.py`.

### 8.1 `allure_down` — Hold Back / Reduce Allure

- **Manifest ID:** `ui.icon.allure_down` | **File:** `game/art/ui/icons/allure_down.svg`
- **Silhouette & Details:** Muted plum-navy heart shifted upper-left, cooled by a high-contrast pale-steel downward chevron (`v`, `#B8C8F2`/`#5E6FA8`) anchored at lower-right (`hold_back.json`, `-1 Allure`). Distinct from `allure` (crimson heart + diagonal gold ribbon) and `debuff` (bare double down-chevrons).

### 8.2 `escalate` — Escalate / Rising Intensity

- **Manifest ID:** `ui.icon.escalate` | **File:** `game/art/ui/icons/escalate.svg`
- **Silhouette & Details:** Three ascending stepped bars (plum → crimson → mustard gold) crowned by a bold diagonal up-right ivory/gold surge arrow (`↗`). Distinct from `buff` (floating double up-chevrons) and `energy` (single lightning bolt).

### 8.3 `pressure` — Crushing AoE Pressure

- **Manifest ID:** `ui.icon.pressure` | **File:** `game/art/ui/icons/pressure.svg`
- **Silhouette & Details:** Heavy descending steel-navy weight block + gold bar compressing twin radiating crimson/gold shockwave arcs along the floor (`pressure.json`, AoE damage). Distinct from `debuff` (thin chevrons) and `target_all` (3 pips in brackets).

### 8.4 `lunge` — Piercing Forward Lunge

- **Manifest ID:** `ui.icon.lunge` | **File:** `game/art/ui/icons/lunge.svg`
- **Silhouette & Details:** Sharp horizontal steel-and-ivory spearhead with gold collar thrusting right, trailed by twin horizontal crimson/gold speed needles (`lunge.json`). Distinct from `damage` (diagonal `45°` dagger + curved slash) and `advance` (block arrow + step chevrons).

### 8.5 `pivot` — Angular Footwork Pivot

- **Manifest ID:** `ui.icon.pivot` | **File:** `game/art/ui/icons/pivot.svg`
- **Silhouette & Details:** Solid faceted gold circular pivot hub dead-center flanked by two sharp 90° angular L-turn arrows (upper navy→ivory right, lower plum→crimson left; `pivot.json`). Distinct from `stance_flip` (smooth curved circle arrows + tiny diamond spark).

### 8.6 `tempo` — Metronome Cadence / Tempo

- **Manifest ID:** `ui.icon.tempo` | **File:** `game/art/ui/icons/tempo.svg`
- **Silhouette & Details:** Classic trapezoidal navy-and-gold cel metronome with recessed beat scale, angled ivory-gold pendulum needle + sliding weight, and flanking crimson/gold beat pips (`tempo.json`). Distinct from `energy_next` (pinched hourglass + mini-bolt).

### 8.7 `afterglow` — Lingering Afterglow Crescent

- **Manifest ID:** `ui.icon.afterglow` | **File:** `game/art/ui/icons/afterglow.svg`
- **Silhouette & Details:** Lush warm gold-and-ivory waning crescent moon cradling a soft crimson-lilac 4-point lingering ember star (`afterglow.json`). Distinct from `climax` (explosive 8-point symmetrical starburst) and `stun` (3 loose small stars).

### 8.8 `cross` — Crossed Twin Blades

- **Manifest ID:** `ui.icon.cross` | **File:** `game/art/ui/icons/cross.svg`
- **Silhouette & Details:** Symmetrical `×` of two crossed steel-and-gold daggers (`-135°` and `-45°`) meeting at a crisp gold/ivory clash spark dead-center (`cross.json`). Distinct from single-blade `damage`, `parry`, `feint`, and broken `weak`.

### 8.9 v6 `32 px` Pair-Distinction Addendum (verified on 40-icon `pairs_bw32.png`)

1. **`allure_down` vs `allure`:** Muted heart + bold lower-right down-chevron vs bright heart + diagonal ribbon tails.
2. **`escalate` vs `buff` & `pressure` vs `debuff`:** Three grounded stair bars + diagonal arrow vs floating chevrons; heavy solid weight block + floor waves vs thin chevrons.
3. **`lunge` vs `damage` vs `advance` vs `cross`:** Horizontal spearhead + speed lines (`lunge`) vs single diagonal `45°` dagger + arc (`damage`) vs step-chevrons + arrow (`advance`) vs symmetrical crossed twin blades `×` (`cross`).
4. **`pivot` vs `stance_flip`, `tempo` vs `energy_next`, `afterglow` vs `climax`:** Square 90° L-arrows + big round hub vs curved circular arrows; trapezoidal metronome + needle vs pinched hourglass + bolt; crescent moon + nestled star vs symmetrical 8-ray supernova.


---

## 9. Icon Set v7 — Encounter Intents, Combat HUD & Named Card Icons (Sprint 32 T196 — 48-Icon Kit)

Grounded in the full `game/data/` audit (`docs/planning/ui-icon-backlog.md`): `charge` (`elite_rival_adept`, `chime_heart_bell`), `multi_hit` (`e3_twin_blades`, `scissor_glaive_dancer` `times: 2`), `attack_block` (`elite_rival_adept`, `ember_retort_still` compound intent), `face_neutral` (`decks/*.json` `allure_neutral_max` band), `hp` (`player_hp` / enemy `hp` across all 10 encounters), `deck` (`decks/*.json` deck stack), `anchor` (`cards/p_b/anchor.json`), and `withdraw` (`cards/p_a/withdraw.json`). All 8 follow §1 (`128×128`, `8 px` padding, `4 px` `#1E1824` ink strokes, `315°` up-left light, shared card-art palette, plain SVG hygiene), with tracked `png/<id>_{128,32}.png` exports (`32 px` integer-scale `--export-png-antialias=1`) and `contact_sheet.png` + `pairs_bw32.png` rebuilt across all **48 icons** via `pipeline/src/assets/icons/icon_sheet.py`.

### 9.1 `charge` — Enemy Charge-Up Intent
- **Manifest ID:** `ui.icon.charge` | **File:** `game/art/ui/icons/charge.svg`
- **Silhouette & Details:** Dense crimson-gold energy orb with blazing ivory diamond core surrounded by 4 inward-pointing gold energy triangles (distinct from `target_single`'s thin reticle ring and `climax`'s outward spiky burst).

### 9.2 `multi_hit` — Multi-Strike Intent (`times: 2+`)
- **Manifest ID:** `ui.icon.multi_hit` | **File:** `game/art/ui/icons/multi_hit.svg`
- **Silhouette & Details:** Three crisp parallel diagonal ivory-gold-crimson slash streaks climbing up-right with a leading impact sparkle (distinct from single-dagger `damage` and crossed `cross`).

### 9.3 `attack_block` — Compound Attack + Block Intent
- **Manifest ID:** `ui.icon.attack_block` | **File:** `game/art/ui/icons/attack_block.svg`
- **Silhouette & Details:** Compact steel-and-gold heater shield anchored lower-left overlapped by a gleaming diagonal dagger + crimson strike arc slicing up-right (reads immediately as combined offense+defense intent).

### 9.4 `face_neutral` — Neutral Allure Band (`4–6`)
- **Manifest ID:** `ui.icon.face_neutral` | **File:** `game/art/ui/icons/face_neutral.svg`
- **Silhouette & Details:** Gold-bezel split circular medallion (cool Composure navy left, warm Abandon plum right) bisected by a level horizontal gold balance bar + central ivory gem (completes the 3-band triad with `face_composure` shield and `face_abandon` flame).

### 9.5 `hp` — Health / Vitality HUD Icon
- **Manifest ID:** `ui.icon.hp` | **File:** `game/art/ui/icons/hp.svg`
- **Silhouette & Details:** Angular faceted crimson crystal heart (no ribbon, sharp cut facets) crossed horizontally by a crisp ivory ECG heartbeat pulse line (100% distinct from smooth ribboned `allure`, jade cross `heal`, and `allure_down`).

### 9.6 `deck` — Deck / Draw Pile Stack
- **Manifest ID:** `ui.icon.deck` | **File:** `game/art/ui/icons/deck.svg`
- **Silhouette & Details:** Neat 3-card stacked deck pile (navy/plum/dark tiers) with an ornate central gold diamond card-back seal and no arrow (distinct from `draw`'s 2 fanned cards + gold up-arrow and `retain`'s padlocked card).

### 9.7 `anchor` — Stance Anchor (`anchor.json`)
- **Manifest ID:** `ui.icon.anchor` | **File:** `game/art/ui/icons/anchor.svg`
- **Silhouette & Details:** Classic heavy steel-navy nautical anchor with gold top mooring ring, horizontal gold crossbar stock, and upturned gold flukes (unique silhouette across all 48 icons).

### 9.8 `withdraw` — Tactical Withdraw (`withdraw.json`)
- **Manifest ID:** `ui.icon.withdraw` | **File:** `game/art/ui/icons/withdraw.svg`
- **Silhouette & Details:** Bold left-pointing steel-navy retreat arrow pulling away from a vertical golden front-line barrier bar, accented with twin lilac motion ticks (inverse direction + barrier bar vs `advance`'s right-pointing step arrow).

### 9.9 v7 `32 px` Pair-Distinction Addendum (verified on 48-icon `pairs_bw32.png`)
1. **`hp` vs `allure` vs `allure_down`:** Angular crystal heart + white ECG pulse line vs smooth heart + diagonal ribbon vs muted heart + down-chevron.
2. **`charge` vs `target_single` vs `climax`:** Solid core orb + 4 inward triangles vs hollow ring + cardinal ticks vs spiky 8-ray outward starburst.
3. **`multi_hit` vs `damage` vs `cross` & `attack_block` vs `block`:** Three parallel slash arcs vs single dagger vs crossed `×` blades; shield+dagger compound silhouette vs solo shield.
4. **`face_neutral` vs `face_composure` vs `face_abandon`, `deck` vs `draw`, `withdraw` vs `advance`, `anchor`:** Round split balance medallion vs tall diamond shield vs jagged flame; neat 3-card stack vs fanned cards + up-arrow; left arrow + right wall bar vs right arrow + step chevrons; unique anchor flukes.

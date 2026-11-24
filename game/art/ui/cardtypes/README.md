# Card-Type Icon Spec — `attack` / `skill` / `power` (T202)

**Date:** 2026-11-24
**Author:** `kimi` (`agent/kimi`)
**Status:** spec plus first-draft SVGs (`attack.svg`, `skill.svg`, `power.svg` with `png/<id>_{128,32}.png` and `contact_sheet.png`, drawn by Claude (Fernandes's), T212, 2026-11-24). The owner has not approved the spec or the drawings; the rows stay unregistered. `skill` was redrawn on 2026-11-24 as a rope tied in a trefoil knot with over/under crossings, after the owner asked for a real knot.

Card-type emblems sit on the card frame (top-left corner, beside/below the cost gem) to carry card taxonomy at a glance, the way Slay the Spire's attack/skill/power frames do. Family home: this directory (`game/art/ui/cardtypes/`), separate from `icons/` (keyword semantics), `relics/` (run items), and `cards/` (card back + rarity pips).

## 1. Grounding (honest)

**No `type` field exists in `game/data/cards/` today** — a card is `{id, name, cost, text, effects[]}` (`game/tools/art/comfyui/clips/_schema.json`-validated), and all 13 live `effects[].type` values already map 1:1 onto the keyword icon kit (T196 audit). Card *types* are therefore **forward vocabulary**: the rules core will need a type discriminator as soon as effects that care about card class land (e.g. "your next Attack deals +3", "Skills cost 0 this turn"). Anchors:

- `attack` — the locked shared primitive Strike/damage family (`rules-v0.md` Q20; `damage` effect in 28/28 cards that deal damage);
- `skill` — the Block/Draw/utility family (`block`, `draw`, retain Q3, stance flips Q18);
- `power` — persistent/stance/trigger effects (Q9 passive triggers, Q19 stance passives, `rules-v0.md` §7 row 9).

When a `type` field lands in card data, these three emblems map straight onto it.

## 2. Shared template rules

Identical conformance to `docs/planning/ui-icon-spec.md` §1 (copy the relic `_template.svg` palette defs):

- `128×128` viewBox, `8 px` safe padding; outer stroke `4 px` / inner `2.5 px` ink `#1E1824`, round joins/caps;
- light strictly up-left (`315°`); card-art palette tokens only; plain SVG (no scripts/refs/text elements);
- exports `png/<id>_{128,32}.png` via Inkscape CLI, `32 px` integer-scale `--export-png-antialias=1`;
- proposed manifest IDs `ui.cardtype.attack` / `ui.cardtype.skill` / `ui.cardtype.power` (new prefix — Mistral's T204 validator work registers the row shape).

## 3. Per-icon spec

### 3.1 `attack` — Attack Strike Chevron

- **Silhouette:** three stacked diagonal chevron blades sweeping up-right (like `>>>` made of katana-thin parallelograms), the middle chevron longest; reads as "offensive motion" without duplicating `ui.icon.damage` (single slash + impact) or `ui.icon.strike`'s coverage by the damage icon.
- **Inner details (2):** crimson edge band on the leading chevron; ivory glint tick on the top edge.
- **Colour roles:** body `abandon_crimson`/`abandon_shadow` lower-right band, ink strokes.
- **32 px read:** three forward ticks — unmistakably "attack".

### 3.2 `skill` — Skill Knot

- **Silhouette:** a compact slip-knot / figure-eight loop (continuity of the `weave` S-ribbon language but closed and symmetrical), suggesting technique rather than force; distinct from `ui.icon.weave` (open S-ribbon) and `ui.icon.focus` (targeted diamond).
- **Inner details (2):** `plum_light` upper-left loop band; small ivory crossing-gleam where the loops cross.
- **Colour roles:** body `plum_base`, shadow `navy_shadow` accent under the crossing.
- **32 px read:** a tied loop — "skill/technique".

### 3.3 `power` — Power Core

- **Silhouette:** a bold upright octagonal core (like a cut gem / battery cell) with a short vertical energy riser at the top and a grounded foot at the bottom; distinct from `ui.icon.energy` (diagonal bolt) and `ui.relic.energy_bank` (jar).
- **Inner details (2):** inner facet diamond in `mustard_light`; lower-right `mustard_shadow` cel band.
- **Colour roles:** body `mustard_base` (energy family), ink strokes, ivory facet glint.
- **32 px read:** a standing cell — "power".

## 4. `32 px` pair-distinction plan

| Pair | Grayscale separator |
| --- | --- |
| `attack` ↔ `damage` | three ticks vs single slash |
| `attack` ↔ `advance` (forward arrow) | stacked ticks vs one arrow + chevrons |
| `skill` ↔ `weave` | closed knot vs open ribbon |
| `skill` ↔ `focus` | loop vs diamond |
| `power` ↔ `energy` | standing cell vs diagonal bolt |
| `power` ↔ `energy_bank` (relic) | octagon vs jar |
| `power` ↔ `cost` (gem) | faceted cell with riser vs cut gem |

Checklist before ship (extends `ui-icon-spec.md` §3): all three pass `svg_problems`; `pairs_bw32.png` (via `icon_sheet.py --dir cardtypes`) shows the three silhouettes distinct from each other and from every row in the §4 table; sheet reviewed by owner before manifest rows.

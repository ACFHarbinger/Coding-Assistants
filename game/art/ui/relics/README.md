# Relic Icon Set v1 + v2 (T192, T202)

**Date:** 2026-11-23 (v1), 2026-11-24 (v2 round 2 + card-type spec)
**Author:** `kimi` (`agent/kimi`)
**Status:** v1+v2 authored (12 icons), pending owner keep. No manifest rows yet — Mistral registers `ui.relic.*` draft rows once the owner keeps the set (same handoff as T172/T182).

Relic icons live here, separate from the card-keyword kit (`game/art/ui/icons/`, 48 icons post-T196), the map/node set (`game/art/ui/map/`, T188), the card back/pips (`game/art/ui/cards/`, T178), and the sound-free feedback controls (`game/art/ui/feedback/`, T198), so each UI family keeps its own manifest namespace.

## Grounding (read before judging)

There is **no relic data live in `game/data/` yet** — `rules-v0.md` Q2's energy-banking "artifact or relic list" is still an open follow-up. Like T172's status-effect set, this is the **forward relic vocabulary**, each icon anchored to a locked rule or roadmap feature:

### v1 (T192)

| Icon | Proposed manifest ID | Concept | Rules anchor |
| --- | --- | --- | --- |
| `energy_bank` | `ui.relic.energy_bank` | Energy banking | Q2: banking "available through an artifact or relic" |
| `allure_charm` | `ui.relic.allure_charm` | Raise initial Allure | Q11: "items or character abilities can raise it" |
| `climax_surge` | `ui.relic.climax_surge` | Climax/break threshold | Q14: "reaching 10 emits a climax or break event" |
| `stance_core` | `ui.relic.stance_core` | Stance passive | Q19/Q18: innate stance modifiers, card-driven flip |
| `gold_cache` | `ui.relic.gold_cache` | Gold/fortune | Roadmap run-coach feature list (gold as a run feature) |
| `vigor_heart` | `ui.relic.vigor_heart` | Max HP / vigor | Shared HP primitive (`heal` card data, rules-v0 §8) |

### v2 round 2 (T202)

| Icon | Proposed manifest ID | Concept | Rules anchor |
| --- | --- | --- | --- |
| `draw_orb` | `ui.relic.draw_orb` | Card draw | Q1: fixed draw count per turn (a relic can bend it) |
| `retain_clasp` | `ui.relic.retain_clasp` | Retain | Q3: retain ability, "innate or added" |
| `aegis_plate` | `ui.relic.aegis_plate` | Block | Q4/Q21: block timing and lifetime rules |
| `trigger_gear` | `ui.relic.trigger_gear` | Passive triggers | Q9: `OnPlay` + `OnTurnStart`/`OnTurnEnd`/`OnThresholdCrossed` |
| `hex_ward` | `ui.relic.hex_ward` | Status ward | Q10: the shared status primitive (damage mod + tick) |
| `duelist_medal` | `ui.relic.duelist_medal` | Parry / riposte | Q20: Parry among the locked shared primitives |

When the owner authors the relic list, names and effects map onto these twelve buckets; new concepts extend the set in the same style.

## Style conformance

Same shared template rules as `docs/planning/ui-icon-spec.md` §1 (the relic `_template.svg` carries the palette defs):

- `128×128` viewBox, `8 px` safe padding (active silhouette inside `[8,120]²`);
- outer stroke `4 px` / inner detail `2.5–3 px` ink `#1E1824`, round joins/caps;
- light strictly up-left (`315°`): crisp upper-left highlight band + hard lower-right cel shadow, no blurs/gradients;
- card-art palette tokens (`ink`, `plum_*`, `mustard_*`, `navy_*`, `abandon_*`, `ivory_hi`);
- plain SVG only: no scripts, no external refs, no text elements (all 13 masters pass `icon_check.svg_problems`).

## Silhouettes & pair distinction

| Icon | Silhouette (1 bold outer shape + ≤3 inner cel details) | 32 px read |
| --- | --- | --- |
| `aegis_plate` | Round navy buckler, concentric ring, gold boss, rim rivets | Ringed disc with centre dot |
| `allure_charm` | Plum teardrop pendant in an ink bail ring, crimson tip | Teardrop with ring on top |
| `climax_surge` | Crimson orb + eight-ray gold sunburst + specular gleam | Spiky sunburst |
| `draw_orb` | Navy crystal orb storing a white card silhouette | Card rectangle in a disc |
| `duelist_medal` | Crimson ribbon + gold medal, crossed blades emboss + spark | Medal with ribbon |
| `energy_bank` | Rounded navy jar + gold cap + stored bolt + ivory gleam bar | Battery jar (rectangle) |
| `gold_cache` | Two stacked gold coins + leaning star-embossed coin + gleam | Stacked ellipses |
| `hex_ward` | Hanging navy ward tag, crimson broken-hex glyph, string | Tag/pendant shape |
| `retain_clasp` | Gold clasp band pinning a navy card, rivets, hanging tail | Top band over a card |
| `stance_core` | Split disc: navy left / crimson right, pivot dot, flip arrowheads | Two-tone half disc |
| `trigger_gear` | Gold eight-tooth cog, plum threshold gem hub | Chunky cog |
| `vigor_heart` | Bold crimson heart + ivory gleam + lower-right shadow | Heart |

Checked on `pairs_bw32.png` (32 px grayscale strip): all twelve silhouettes are mutually distinct — the three disc shapes survive grayscale by inner structure (`aegis_plate` ring+boss, `draw_orb` card rectangle, `stance_core` half-tone split), and `trigger_gear` (chunky teeth) separates from `climax_surge` (thin rays). Cross-set pairs to keep apart:

- `energy_bank` ↔ `ui.icon.energy` (bare bolt) — jar silhouette wins;
- `allure_charm` ↔ `ui.icon.allure` (crest) — pendant vs crest;
- `climax_surge` ↔ `ui.icon.climax` (keyword burst) — sunburst ring + shaded orb;
- `stance_core` ↔ `ui.icon.stance_flip` (arrows) — split disc vs arrow pair;
- `gold_cache` ↔ `ui.map.shop` (T188 pouch) — coins vs pouch;
- `vigor_heart` ↔ `ui.icon.heal` (cross) — heart vs cross;
- `draw_orb` ↔ `ui.icon.draw` (fanned cards) — orb vs fan;
- `retain_clasp` ↔ `ui.icon.retain` (held card) — clamp band vs held card;
- `aegis_plate` ↔ `ui.icon.block` (kite shield) / `ui.icon.shield_up` (heater) — round plate vs shields;
- `duelist_medal` ↔ `ui.icon.parry` (deflect glyph) — medal vs action glyph;
- `hex_ward` ↔ `ui.icon.weak` (status arrow) — tag vs arrow;
- `trigger_gear` ↔ `ui.icon.energy_next` (tempo glyph) — cog vs arrow loop.

## Exports & sheets (reproduce)

```bash
# PNGs (Inkscape 1.4.3 CLI; 32 px integer-scale, zero resampling)
for id in aegis_plate allure_charm climax_surge draw_orb duelist_medal energy_bank \
          gold_cache hex_ward retain_clasp stance_core trigger_gear vigor_heart; do
  inkscape game/art/ui/relics/$id.svg --export-type=png --export-filename=game/art/ui/relics/png/${id}_128.png \
    --export-width=128 --export-height=128 --export-background-opacity=0
  inkscape game/art/ui/relics/$id.svg --export-type=png --export-filename=game/art/ui/relics/png/${id}_32.png \
    --export-width=32 --export-height=32 --export-background-opacity=0 --export-png-antialias=1
done
# Review sheets (T192: icon_sheet.py gained --dir; default stays icons)
python3 pipeline/src/assets/icons/icon_sheet.py --dir relics
```


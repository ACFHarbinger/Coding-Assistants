# Relic Icon Set v1 (T192)

**Date:** 2026-11-23
**Author:** `kimi` (`agent/kimi`)
**Status:** v1 authored, pending owner keep. No manifest rows yet — Mistral registers `ui.relic.*` draft rows once the owner keeps the set (same handoff as T172/T182).

Relic icons live here, separate from the card-keyword kit (`game/art/ui/icons/`, 32 icons), the map/node set (`game/art/ui/map/`, T188), and the card back/pips (`game/art/ui/cards/`, T178), so each UI family can evolve its own manifest namespace.

## Grounding (read before judging)

There is **no relic data live in `game/data/` yet** — `rules-v0.md` Q2's energy-banking "artifact or relic list" is still an open follow-up. Like T172's status-effect set (six forward vocabulary icons with one data-live effect), this is the **forward relic vocabulary**, with each icon anchored to a locked rule or roadmap feature:

| Icon | Proposed manifest ID | Concept | Rules anchor |
| --- | --- | --- | --- |
| `energy_bank` | `ui.relic.energy_bank` | Energy banking | Q2: banking "available through an artifact or relic" |
| `allure_charm` | `ui.relic.allure_charm` | Raise initial Allure | Q11: "items or character abilities can raise it" |
| `climax_surge` | `ui.relic.climax_surge` | Climax/break threshold | Q14: "reaching 10 emits a climax or break event" |
| `stance_core` | `ui.relic.stance_core` | Stance passive | Q19/Q18: innate stance modifiers, card-driven flip |
| `gold_cache` | `ui.relic.gold_cache` | Gold/fortune | Roadmap run-coach feature list (gold as a run feature) |
| `vigor_heart` | `ui.relic.vigor_heart` | Max HP / vigor | Shared HP primitive (`heal` card data, rules-v0 §8) |

When the owner authors the relic list, names and effects map onto these six buckets; new concepts extend the set in the same style.

## Style conformance

Same shared template rules as `docs/planning/ui-icon-spec.md` §1 (the relic `_template.svg` carries the palette defs):

- `128×128` viewBox, `8 px` safe padding (active silhouette inside `[8,120]²`);
- outer stroke `4 px` / inner detail `2.5–3 px` ink `#1E1824`, round joins/caps;
- light strictly up-left (`315°`): crisp upper-left highlight band + hard lower-right cel shadow, no blurs/gradients;
- card-art palette tokens (`ink`, `plum_*`, `mustard_*`, `navy_*`, `abandon_*`, `ivory_hi`);
- plain SVG only: no scripts, no external refs, no text elements (all 7 masters pass `icon_check.svg_problems`).

## Silhouettes & pair distinction

| Icon | Silhouette (1 bold outer shape + ≤3 inner cel details) | 32 px read |
| --- | --- | --- |
| `energy_bank` | Rounded navy jar + gold cap + stored bolt + ivory gleam bar | Battery jar (rectangle), bolt inside |
| `allure_charm` | Plum teardrop pendant in an ink bail ring, crimson tip | Teardrop with ring on top |
| `climax_surge` | Crimson orb + eight-ray gold sunburst + specular gleam | Spiky sunburst |
| `stance_core` | Split disc: navy left / crimson right, pivot dot, two flip arrowheads | Two-tone disc with divider |
| `gold_cache` | Two stacked gold coins + leaning star-embossed coin + gleam | Stacked ellipses |
| `vigor_heart` | Bold crimson heart + ivory gleam + lower-right shadow | Heart |

Checked on `pairs_bw32.png` (32 px grayscale strip): all six silhouettes are mutually distinct. Cross-set pairs to keep apart:

- `energy_bank` ↔ `ui.icon.energy` (bare bolt) — jar silhouette wins;
- `allure_charm` ↔ `ui.icon.allure` (crest) — pendant vs crest;
- `climax_surge` ↔ `ui.icon.climax` (keyword burst) — sunburst ring + shaded orb vs text-adjacent burst;
- `stance_core` ↔ `ui.icon.stance_flip` (arrows) — split disc vs arrow pair;
- `gold_cache` ↔ `ui.map.shop` (T188 pouch) — coins vs pouch;
- `vigor_heart` ↔ `ui.icon.heal` (cross) — heart vs cross.

## Exports & sheets (reproduce)

```bash
# PNGs (Inkscape 1.4.3 CLI; 32 px integer-scale, zero resampling)
for id in energy_bank allure_charm climax_surge stance_core gold_cache vigor_heart; do
  inkscape game/art/ui/relics/$id.svg --export-type=png --export-filename=game/art/ui/relics/png/${id}_128.png \
    --export-width=128 --export-height=128 --export-background-opacity=0
  inkscape game/art/ui/relics/$id.svg --export-type=png --export-filename=game/art/ui/relics/png/${id}_32.png \
    --export-width=32 --export-height=32 --export-background-opacity=0 --export-png-antialias=1
done
# Review sheets (T192: icon_sheet.py gained --dir; default stays icons)
python3 game/tools/art/icon_sheet.py --dir relics
```

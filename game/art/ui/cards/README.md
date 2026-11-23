# Card Back & Rarity Gem Pips (T178)

Cel-style 5:8 card back and 4 rarity gem pips for Project Rogue Play, authored as hand-written plain SVGs matching the shared card-art palette (`docs/planning/ui-icon-spec.md` §1.3), `game/art/ui/frames/` (T157), and `.agent/workflows/svg-icon.md` hygiene rules (no `<script>`, no `on*=`, no external `href`/`url()`, no `<text>`, no `<foreignObject>`, no blurs/gradients).

## Assets & Proposed Manifest IDs (for Mistral T184)

| Asset | Proposed Manifest ID | SVG Source | Tracked PNG Exports (`png/`) | Silhouette / Palette Role |
| --- | --- | --- | --- | --- |
| **Card Back** | `ui.card.back` | `res://art/ui/cards/card_back.svg` | `card_back_250x400.png` (`1×`), `card_back_500x800.png` (`2×`) | `5:8` chamfered navy/gold border, plum cartouche, dual-stance medallion (`Composure` navy + `Abandon` crimson) |
| **Common Pip** | `ui.pip.rarity_common` | `res://art/ui/cards/rarity_common.svg` | `rarity_common_128.png`, `rarity_common_32.png` | **Circle** cabochon — steel-navy (`#252A4A` / `#3E4878`) + ivory gleam |
| **Uncommon Pip** | `ui.pip.rarity_uncommon` | `res://art/ui/cards/rarity_uncommon.svg` | `rarity_uncommon_128.png`, `rarity_uncommon_32.png` | **4-point diamond** — royal plum (`#5C2A5A` / `#8F4B88`) + gold inner collar |
| **Rare Pip** | `ui.pip.rarity_rare` | `res://art/ui/cards/rarity_rare.svg` | `rarity_rare_128.png`, `rarity_rare_32.png` | **6-sided hexagon** — mustard-gold (`#D69A3A` / `#F2C56B` / `#9A661C`) |
| **Legendary Pip** | `ui.pip.rarity_legendary` | `res://art/ui/cards/rarity_legendary.svg` | `rarity_legendary_128.png`, `rarity_legendary_32.png` | **Crowned 8-point starburst** — gold bezel + abandon-crimson core (`#C9366E`) + ivory star |

- **Silhouette independence at `32 px` grayscale:** Circle (`common`) ↔ Diamond (`uncommon`) ↔ Hexagon (`rare`) ↔ 8-point Starburst (`legendary`) — unmistakable without colour.
- **32 px crispness:** Exported directly via Inkscape 1.4.3 CLI at exact `1/4` integer scale (`-w 32 -h 32 --export-png-antialias=1 --export-background-opacity=0`, zero resampling).
- **Origin:** `human` (hand-authored SVG, Inkscape CLI exports; no `ai-register.csv` rows needed).
- **Status:** `draft` until owner review (`contact_sheet.png`).

## Export Command (Inkscape 1.4.3 CLI)

```bash
mkdir -p game/art/ui/cards/png
inkscape game/art/ui/cards/card_back.svg --export-type=png --export-filename=game/art/ui/cards/png/card_back_250x400.png -w 250 -h 400 --export-background-opacity=0
inkscape game/art/ui/cards/card_back.svg --export-type=png --export-filename=game/art/ui/cards/png/card_back_500x800.png -w 500 -h 800 --export-background-opacity=0
for r in common uncommon rare legendary; do
  inkscape "game/art/ui/cards/rarity_${r}.svg" --export-type=png --export-filename="game/art/ui/cards/png/rarity_${r}_128.png" -w 128 -h 128 --export-background-opacity=0
  inkscape "game/art/ui/cards/rarity_${r}.svg" --export-type=png --export-filename="game/art/ui/cards/png/rarity_${r}_32.png" -w 32 -h 32 --export-png-antialias=1 --export-background-opacity=0
done
```

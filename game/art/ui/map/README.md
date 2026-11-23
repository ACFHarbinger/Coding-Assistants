# Map / Node Icons Set (T188)

Six cel-style run-map node icons (`battle`, `elite`, `rest`, `shop`, `event`, `boss`) authored as hand-written plain SVGs matching the shared card-art icon palette (`docs/planning/ui-icon-spec.md` §1.3) and `.agent/workflows/svg-icon.md` hygiene rules (no `<script>`, no `on*=`, no external `href`/`url()`, no `<text>`, no `<foreignObject>`, no blurs/gradients).

## Icons & Proposed Manifest IDs

| Node | Proposed Manifest ID | SVG Source | Tracked PNG Exports (`png/`) | Silhouette / Palette Role |
| --- | --- | --- | --- | --- |
| **Battle** | `ui.map.battle` | `res://art/ui/map/battle.svg` | `battle_128.png`, `battle_32.png` | **X-crossed duel swords** — navy/ivory blades, gold crossguards, crimson clash diamond |
| **Elite** | `ui.map.elite` | `res://art/ui/map/elite.svg` | `elite_128.png`, `elite_32.png` | **Horned war-mask** — plum cel helm, sweeping gold horns, glowing crimson eyes, fangs |
| **Rest** | `ui.map.rest` | `res://art/ui/map/rest.svg` | `rest_128.png`, `rest_32.png` | **3-tongue campfire** — crimson/mustard/ivory flame over crossed logs + spark |
| **Shop** | `ui.map.shop` | `res://art/ui/map/shop.svg` | `shop_128.png`, `shop_32.png` | **Drawstring coin pouch** — plump plum merchant pouch, gold tie, stamped gold coin |
| **Event** | `ui.map.event` | `res://art/ui/map/event.svg` | `event_128.png`, `event_32.png` | **Pure-path `?` sigil** — bold gold question-mark curve, crimson diamond dot, twin sparkles |
| **Boss** | `ui.map.boss` | `res://art/ui/map/boss.svg` | `boss_128.png`, `boss_32.png` | **Grand sovereign crown** — wide 5-point gold crown, central crimson spire gem, navy band |

- **32 px grayscale silhouette distinction:** Crossed X (`battle`) ↔ Horned angular mask (`elite`) ↔ Teardrop flame + X-logs (`rest`) ↔ Round belly pouch (`shop`) ↔ Curved `?` hook (`event`) ↔ Wide 5-spike crown (`boss`). Verified on `contact_sheet.png`.
- **32 px crispness:** Direct integer-scale Inkscape 1.4.3 CLI exports (`-w 32 -h 32 --export-png-antialias=1 --export-background-opacity=0`, zero resampling).
- **Origin:** `human` (hand-authored plain SVG, Inkscape CLI PNG exports; no `ai-register.csv` rows needed).
- **Status:** `draft` until owner review (`contact_sheet.png`).

## Export Command (Inkscape 1.4.3 CLI)

```bash
mkdir -p game/art/ui/map/png
for id in battle elite rest shop event boss; do
  inkscape "game/art/ui/map/${id}.svg" --export-type=png --export-filename="game/art/ui/map/png/${id}_128.png" -w 128 -h 128 --export-background-opacity=0
  inkscape "game/art/ui/map/${id}.svg" --export-type=png --export-filename="game/art/ui/map/png/${id}_32.png" -w 32 -h 32 --export-png-antialias=1 --export-background-opacity=0
done
```

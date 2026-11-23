# Card-Frame Border Set (T157)

Cel-style 5:8 card-frame borders for Project Rogue Play, authored as plain hand-written SVGs using the shared card-art icon palette (`docs/planning/ui-icon-spec.md` §1.3) and `.agent/workflows/svg-icon.md` hygiene rules (no `<script>`, no `on*=`, no external `href`/`url()`, no `<text>`, no `<foreignObject>`, no blurs/gradients).

## Aspect Ratio & 9-Slice Margins

- **Aspect ratio:** `5:8` (matches `game/scenes/ui/card_frame.tscn` `140×224`).
- **Canonical SVG canvas:** `250×400` (`viewBox="0 0 250 400"`).
- **Interior cutout:** `x ∈ [16, 234]`, `y ∈ [16, 384]` (100% transparent so the border overlays card paper/art cleanly).
- **Godot `NinePatchRect` / `StyleBoxTexture` 9-slice margins:**

| Export size | `patch_margin_left` | `patch_margin_top` | `patch_margin_right` | `patch_margin_bottom` |
| --- | ---: | ---: | ---: | ---: |
| `250×400` (`1×`) | `28` | `36` | `28` | `36` |
| `500×800` (`2×`) | `56` | `72` | `56` | `72` |

All corner brackets, clasps, crowns, and gems sit strictly inside the 4 corner boxes so horizontal and vertical rails stretch without distortion.

## Rarities & Proposed Manifest IDs (for Mistral T163)

| Rarity | Manifest ID | SVG source | PNG exports (Inkscape 1.4.3 CLI) | Palette |
| --- | --- | --- | --- | --- |
| **Common** | `ui.frame.card_common` | `res://art/ui/frames/common.svg` | `png/common_250x400.png`, `png/common_500x800.png` | Navy-steel (`#252A4A` / `#3E4878` / `#16192E`) + ivory rivets |
| **Uncommon** | `ui.frame.card_uncommon` | `res://art/ui/frames/uncommon.svg` | `png/uncommon_250x400.png`, `png/uncommon_500x800.png` | Plum (`#5C2A5A` / `#8F4B88` / `#D98CD2`) + mustard inner rail & corner clasps |
| **Rare** | `ui.frame.card_rare` | `res://art/ui/frames/rare.svg` | `png/rare_250x400.png`, `png/rare_500x800.png` | Mustard-gold (`#D69A3A` / `#F2C56B` / `#9A661C`) + navy inlay & crimson corner gems |

- **Origin:** `human` (hand-authored SVG, Inkscape CLI PNG exports; no `ai-register.csv` rows needed).
- **Status:** `draft` until owner review (`contact_sheet.png`).

## Export Command

```bash
for id in common uncommon rare; do
  inkscape "game/art/ui/frames/${id}.svg" --export-type=png \
    --export-filename="game/art/ui/frames/png/${id}_250x400.png" \
    -w 250 -h 400 --export-background-opacity=0
  inkscape "game/art/ui/frames/${id}.svg" --export-type=png \
    --export-filename="game/art/ui/frames/png/${id}_500x800.png" \
    -w 500 -h 800 --export-background-opacity=0
done
```

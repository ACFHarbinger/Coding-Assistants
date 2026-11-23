# UI 9-Slice Widget Set (T168)

Cel-style 9-slice UI chrome (`button` normal/hover/pressed, `panel`, `tooltip`) for Project Rogue Play, authored as hand-written plain SVGs matching the shared card-art icon palette (`docs/planning/ui-icon-spec.md` §1.3), `game/art/ui/frames/` (T157), and `.agent/workflows/svg-icon.md` hygiene rules (no `<script>`, no `on*=`, no external `href`/`url()`, no `<text>`, no `<foreignObject>`, no blurs/gradients).

## 9-Slice Patch Margins & Godot Content Margins

Every corner bevel, rivet, clasp, and bracket stays strictly inside its 9-slice corner box so horizontal and vertical rails stretch cleanly in Godot `StyleBoxTexture` / `NinePatchRect`.

| Widget | Manifest ID | Canonical `1×` | `1×` Patch Margins (`L/T/R/B`) | `2×` Export | `2×` Patch Margins (`L/T/R/B`) | Content Margins (`L/T/R/B`) |
| --- | --- | --- | --- | --- | --- | --- |
| **Button Normal** | `ui.widget.button_normal` | `192×64` | `20 / 20 / 20 / 20` | `384×128` | `40 / 40 / 40 / 40` | `18 / 12 / 18 / 12` |
| **Button Hover** | `ui.widget.button_hover` | `192×64` | `20 / 20 / 20 / 20` | `384×128` | `40 / 40 / 40 / 40` | `18 / 12 / 18 / 12` |
| **Button Pressed** | `ui.widget.button_pressed` | `192×64` | `20 / 20 / 20 / 20` | `384×128` | `40 / 40 / 40 / 40` | `18 / 13 / 18 / 11` |
| **Panel** | `ui.widget.panel` | `256×256` | `32 / 32 / 32 / 32` | `512×512` | `64 / 64 / 64 / 64` | `20 / 20 / 20 / 20` |
| **Tooltip** | `ui.widget.tooltip` | `192×96` | `16 / 16 / 16 / 16` | `384×192` | `32 / 32 / 32 / 32` | `12 / 8 / 12 / 8` |

## State & Surface Palette Roles

- **Button Normal (`button_normal.svg`):** Navy-steel body (`#252A4A`), `315°` up-left bevel (`#3E4878` + `#FFF5E4`), lower-right shadow (`#16192E`), `4 px` ink outline (`#1E1824`). Pair with ivory `#F6F4EE` text (`rogue_play.tres`).
- **Button Hover (`button_hover.svg`):** Lifted navy-light center (`#3E4878`) framed by a bright mustard-gold rim (`#D69A3A` / `#F2C56B` / `#9A661C`) and gold diamond corner pips. Matches `rogue_play.tres` amber hover focus.
- **Button Pressed (`button_pressed.svg`):** Plum-navy depressed fill (`#5C2A5A`) with inverted cel lighting (top-left `#16192E` inner shadow, bottom-right `#8F4B88` / `#D98CD2` catch light) so pressed state reads clearly in both colour and grayscale.
- **Panel (`panel.svg`):** Opaque `#16192E` container interior framed by navy-steel bevels, fine `#D69A3A` inner trim, and gold-riveted corner brackets.
- **Tooltip (`tooltip.svg`):** Compact dark `#16192E` callout with plum cel border (`#5C2A5A` / `#8F4B88` / `#D98CD2`) and `#D69A3A` inner hairline for crisp contrast over both dark arenas and light parchment.

- **Origin:** `human` (hand-authored plain SVG, Inkscape 1.4.3 CLI PNG exports under `png/`; no `ai-register.csv` rows needed).
- **Status:** `draft` until owner review (`contact_sheet.png`).

## Export Command (Inkscape 1.4.3 CLI)

```bash
mkdir -p game/art/ui/widgets/png
for id in button_normal button_hover button_pressed; do
  inkscape "game/art/ui/widgets/${id}.svg" --export-type=png --export-filename="game/art/ui/widgets/png/${id}_192x64.png" -w 192 -h 64 --export-background-opacity=0
  inkscape "game/art/ui/widgets/${id}.svg" --export-type=png --export-filename="game/art/ui/widgets/png/${id}_384x128.png" -w 384 -h 128 --export-background-opacity=0
done
inkscape game/art/ui/widgets/panel.svg --export-type=png --export-filename=game/art/ui/widgets/png/panel_256x256.png -w 256 -h 256 --export-background-opacity=0
inkscape game/art/ui/widgets/panel.svg --export-type=png --export-filename=game/art/ui/widgets/png/panel_512x512.png -w 512 -h 512 --export-background-opacity=0
inkscape game/art/ui/widgets/tooltip.svg --export-type=png --export-filename=game/art/ui/widgets/png/tooltip_192x96.png -w 192 -h 96 --export-background-opacity=0
inkscape game/art/ui/widgets/tooltip.svg --export-type=png --export-filename=game/art/ui/widgets/png/tooltip_384x192.png -w 384 -h 192 --export-background-opacity=0
```

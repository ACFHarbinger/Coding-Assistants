# UI Sound-Free Feedback Set (T198)

Cel-style interactive UI feedback controls (`cursor`, `checkbox`, `slider`, `progress bar`, `toggle`) for Project Rogue Play, authored as hand-written plain SVGs matching the shared card-art icon palette (`docs/planning/ui-icon-spec.md` §1.3), `game/art/ui/widgets/` (T168), and `.agent/workflows/svg-icon.md` hygiene rules (plain vector shapes only; no scripts, event handlers, external references, text or foreign-object elements, blurs, or gradients).

Every interactive state pair (`cursor_default` vs `cursor_pointer`, `checkbox_unchecked` vs `checkbox_checked`, `toggle_off` vs `toggle_on`) changes **silhouette, luminance, and shape glyph** simultaneously so muted / sound-free play and grayscale contrast remain unmistakable without audio cues.

## Canonical Sizes, 9-Slice Patch Margins & Hotspots

| Control | Proposed Manifest ID | Canonical `1×` | Secondary Export | 9-Slice Margins (`L/T/R/B` @ `1×`) | Hotspot / Notes |
| --- | --- | :---: | :---: | :---: | --- |
| **Cursor Default** | `ui.feedback.cursor_default` | `64×64` | `32×32` | — | Hotspot `(4, 4)` @ `1×` (`(2, 2)` @ `32 px`); ivory contrast halo for dark arenas |
| **Cursor Pointer** | `ui.feedback.cursor_pointer` | `64×64` | `32×32` | — | Hotspot `(8, 4)` @ `1×` (`(4, 2)` @ `32 px`); gold lance + click-focus ticks + crimson pip |
| **Checkbox Unchecked** | `ui.feedback.checkbox_unchecked` | `64×64` | `32×32` | — | Recessed dark navy cel socket (`#16192E` / `#252A4A`) |
| **Checkbox Checked** | `ui.feedback.checkbox_checked` | `64×64` | `32×32` | — | Gold-rimmed plum socket + oversized ivory/gold checkmark breaking upper-right bevel |
| **Slider Track** | `ui.feedback.slider_track` | `192×32` | `384×64` (`2×`) | `16 / 8 / 16 / 8` | Chamfered recessed navy rail with gold end-cap rivets strictly inside `16 px` caps |
| **Slider Fill** | `ui.feedback.slider_fill` | `192×32` | `384×64` (`2×`) | `16 / 8 / 16 / 8` | Crimson/gold cel active bar aligned to `slider_track` trough (`y = 9..23`) |
| **Slider Grabber** | `ui.feedback.slider_grabber` | `48×48` | `96×96` (`2×`) | — | Faceted gold diamond-shield thumb with navy center jewel |
| **Progress Bar BG** | `ui.feedback.progress_bg` | `256×40` | `512×80` (`2×`) | `20 / 10 / 20 / 10` | Heavy chamfered navy-steel frame with gold corner brackets strictly inside `20 px` caps |
| **Progress Bar Fill** | `ui.feedback.progress_fill` | `256×40` | `512×80` (`2×`) | `20 / 10 / 20 / 10` | Bright cel cobalt-azure fill (`x = 14..242, y = 10..30`) + crisp ivory leading-edge gleam |
| **Toggle Off** | `ui.feedback.toggle_off` | `128×64` | `64×32` | — | Dark track, slate thumb parked **left**, hollow ring (`O`) glyph on right |
| **Toggle On** | `ui.feedback.toggle_on` | `128×64` | `64×32` | — | Gold-rimmed crimson track, bright gold thumb parked **right**, solid bar (`I`) glyph on left |

- **Origin:** `human` (hand-authored plain SVG, Inkscape 1.4.3 CLI PNG exports under `png/`; no `ai-register.csv` rows needed).
- **Status:** `draft` until owner review (`contact_sheet.png`).

## Export Command (Inkscape 1.4.3 CLI)

```bash
mkdir -p game/art/ui/feedback/png
for id in cursor_default cursor_pointer checkbox_unchecked checkbox_checked; do
  inkscape "game/art/ui/feedback/${id}.svg" --export-type=png --export-filename="game/art/ui/feedback/png/${id}_64.png" -w 64 -h 64 --export-background-opacity=0
  inkscape "game/art/ui/feedback/${id}.svg" --export-type=png --export-filename="game/art/ui/feedback/png/${id}_32.png" -w 32 -h 32 --export-png-antialias=1 --export-background-opacity=0
done
for id in slider_track slider_fill; do
  inkscape "game/art/ui/feedback/${id}.svg" --export-type=png --export-filename="game/art/ui/feedback/png/${id}_192x32.png" -w 192 -h 32 --export-background-opacity=0
  inkscape "game/art/ui/feedback/${id}.svg" --export-type=png --export-filename="game/art/ui/feedback/png/${id}_384x64.png" -w 384 -h 64 --export-background-opacity=0
done
inkscape game/art/ui/feedback/slider_grabber.svg --export-type=png --export-filename=game/art/ui/feedback/png/slider_grabber_48.png -w 48 -h 48 --export-background-opacity=0
inkscape game/art/ui/feedback/slider_grabber.svg --export-type=png --export-filename=game/art/ui/feedback/png/slider_grabber_96.png -w 96 -h 96 --export-background-opacity=0
for id in progress_bg progress_fill; do
  inkscape "game/art/ui/feedback/${id}.svg" --export-type=png --export-filename="game/art/ui/feedback/png/${id}_256x40.png" -w 256 -h 40 --export-background-opacity=0
  inkscape "game/art/ui/feedback/${id}.svg" --export-type=png --export-filename="game/art/ui/feedback/png/${id}_512x80.png" -w 512 -h 80 --export-background-opacity=0
done
for id in toggle_off toggle_on; do
  inkscape "game/art/ui/feedback/${id}.svg" --export-type=png --export-filename="game/art/ui/feedback/png/${id}_128x64.png" -w 128 -h 64 --export-background-opacity=0
  inkscape "game/art/ui/feedback/${id}.svg" --export-type=png --export-filename="game/art/ui/feedback/png/${id}_64x32.png" -w 64 -h 32 --export-png-antialias=1 --export-background-opacity=0
done
```

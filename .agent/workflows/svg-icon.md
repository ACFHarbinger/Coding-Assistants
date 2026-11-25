# Workflow: UI icon / vector mark

1. Write or edit `game/art/ui/<name>.svg` (hand-made; commit the source).
2. Export the sizes the game uses with Inkscape (`skills/inkscape`), transparent background, PNG next to the source.
3. Check dimensions with `file`; drop into the manifest as a draft row.

## Registering an icon (T151)

Add a manifest row to `game/data/assets/manifest.json` (status `draft` until the owner promotes to `locked`):

```json
{
  "id": "ui.icon.<id>",
  "kind": "ui_icon",
  "status": "draft",
  "tier": "T2",
  "path": "res://art/ui/icons/<id>.svg",
  "size": "128x128 viewBox, 8 px padding (see _template.svg)",
  "origin": "human",
  "author": "<who drew it> (hand-authored SVG, Inkscape CLI PNG exports)",
  "created": "<date>",
  "notes": "Cel-style per decision 6. PNG exports at art/ui/icons/png/<id>_{32,128}.png (tracked; exports/ is gitignored)."
  "notes": "Cel-style per decision 6. PNG exports at art/ui/icons/png/<id>_{128,32}.png (canonical since T161; exports/ accepted until then)."
}
```

- `game/art/ai-register.csv` gets a row ONLY for AI-assisted files (model/version/licence/seed/prompt). Hand-authored SVGs are `origin: human` and need no register row.
- The rows must land together with the icon files: `asset_rows_check.py` requires every manifest `res://` path to exist, so add rows when the SVGs/PNGs are on main (T149 files on `agent/kimi` at handoff).
- Gate: `python3 pipeline/src/assets/icons/icon_check.py --check` (in `just comfy-check`) verifies each `ui.icon.*` row: SVG exists, `png/<id>_128.png` exists and is exactly 128x128 (PNG IHDR), and the SVG has no `<script>`, no `on*=` handlers, no external `href`/`url()` references, no `<text>`/`<foreignObject>`.
- Current set (T149, Kimi): `cost`, `stance_flip`, `face_composure`, `face_abandon`, `target_single`, `target_all`.
- Gate: `python3 pipeline/src/assets/icons/icon_check.py --check` (in `just comfy-check`) verifies each `ui.icon.*` row: SVG exists and has no `<script>`, no `on*=` handlers, no external `href`/`url()` references, no `<text>`/`<foreignObject>`; the 128x128 PNG export (`png/<id>_128.png` canonical since T161, `exports/` accepted) is required at `locked` and listed as pending for `draft`. The check also prints each row's on-disk sizes.
- Current set (40 icons, all on main; 10 locked T184, 30 draft T194/T204): v1 T149 `cost`, `stance_flip`, `face_composure`, `face_abandon`, `target_single`, `target_all`; v2 T161 `damage`, `block`, `allure`, `draw`; T166 `heal`, `exhaust`, `energy`, `weak`; T172 `buff`, `debuff`, `stun`, `bleed`, `poison`, `shield_up`; T176 `climax`, `discard`, `energy_next`, `focus`, `remove_block`, `retain`; T182 `advance`, `break`, `feint`, `mutual_gaze`, `parry`, `weave`; T186 `afterglow`, `allure_down`, `cross`, `escalate`, `lunge`, `pivot`, `pressure`, `tempo`. Card frames: `ui.frame.card_{common,uncommon,rare}` in `game/art/ui/frames/` (T157, locked T184).
- Map nodes (T188, gemini-2; draft T204): `ui.map.{battle,elite,rest,shop,event,boss}` — SVG at `res://art/ui/map/<id>.svg`, PNG at `png/<id>_{128,32}.png`.
- Relics (T192, kimi; draft T204): `ui.relic.{allure_charm,climax_surge,energy_bank,gold_cache,stance_core,vigor_heart}` — SVG at `res://art/ui/relics/<id>.svg`, PNG at `png/<id>_{128,32}.png`. Round 2 (T202: `draw_orb`, `retain_clasp`, `aegis_plate`, `trigger_gear`, `hex_ward`, `duelist_medal`) registers the same way once merged; card-type emblems (`ui.cardtype.*`, T202 spec) only after the owner approves `game/art/ui/cardtypes/README.md`.
- Widgets (T168, gemini-2; locked T194 after the owner kept the sheet): `ui.widget.{button_normal,button_hover,button_pressed,panel,tooltip}` — SVG at `res://art/ui/widgets/<id>.svg`, 1x PNG at `png/<id>_<W>x<H>.png` (192x64 / 256x256 / 192x96). Only these five ids have a defined 1x size; anything else fails the gate.
- Cards (T178, gemini-2; draft T194): `ui.card.back` (SVG `res://art/ui/cards/card_back.svg`, PNG `png/card_back_250x400.png`) and `ui.pip.rarity_{common,uncommon,rare,legendary}` (SVG `rarity_<name>.svg`, PNG `png/rarity_<name>_128.png`).

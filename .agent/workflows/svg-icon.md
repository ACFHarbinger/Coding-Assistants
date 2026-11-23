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
- Gate: `python3 game/tools/art/comfyui/icon_check.py --check` (in `just comfy-check`) verifies each `ui.icon.*` row: SVG exists, `png/<id>_128.png` exists and is exactly 128x128 (PNG IHDR), and the SVG has no `<script>`, no `on*=` handlers, no external `href`/`url()` references, no `<text>`/`<foreignObject>`.
- Current set (T149, Kimi): `cost`, `stance_flip`, `face_composure`, `face_abandon`, `target_single`, `target_all`.
- Gate: `python3 game/tools/art/comfyui/icon_check.py --check` (in `just comfy-check`) verifies each `ui.icon.*` row: SVG exists and has no `<script>`, no `on*=` handlers, no external `href`/`url()` references, no `<text>`/`<foreignObject>`; the 128x128 PNG export (`png/<id>_128.png` canonical since T161, `exports/` accepted) is required at `locked` and listed as pending for `draft`. The check also prints each row's on-disk sizes.
- Current set (T149, Kimi; draft rows registered T163): `cost`, `stance_flip`, `face_composure`, `face_abandon`, `target_single`, `target_all`. Next 8 per the T155 v2 spec: `damage`, `block`, `allure`, `draw`, `heal`, `exhaust`, `energy`, `weak` (T161 builds the first 4). Card frames: `ui.frame.card_{common,uncommon,rare}` in `game/art/ui/frames/` (T157) — register the same way when those files land.

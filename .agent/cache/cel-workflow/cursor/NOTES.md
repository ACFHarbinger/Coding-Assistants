# Cel finish slice (cursor)

## Shading facts from the ten refs
- Shadows are hard-edged flats: base + 1–2 shadow steps, almost no soft blend on skin/cloth.
- Speculars are solid white graphic shapes (circles, streaks), not soft glows.
- Linework is thin, even, dark brown/black; no sketch jitter or hatch fill.
- Large color fields stay smooth — no grain, no ESRGAN-style edge crunch, no film texture.
- Gloss/wet reads come from hard highlight shapes on otherwise flat fills.
- Backgrounds stay in the same hard-flat language; character edges stay razor-clean.

## This slice
- Owns finish only. Graph is base → sample → decode → ship (WAI-16, sdxl_vae, EmptyLatentImage, denoise token, lanczos ship, SaveImage).
- **No `finish` segment.** `RealESRGAN_x4plus_anime_6B.pth` invents microtexture and line crunch on flat cel color; would not ship it for this target. Do not enable FaceDetailer (softens flats). No extra sampler.
- Style tokens only in `positive_block` / `negative_block` (weights ≤ 1.15). No costume, names, or nude tags.

## ImageQuantize (installed, not whitelisted — leave out of JSON)
If whitelist expands, insert after decode / before ship as a palette flatten (prefer over ESRGAN for this look).

Required inputs (from `/object_info`):
- `image` — IMAGE
- `colors` — INT, default 256, min 1, max 256, step 1
- `dither` — COMBO: `none` | `floyd-steinberg` | `bayer-2` | `bayer-4` | `bayer-8` | `bayer-16`

Output sockets (API order):
- 0: `IMAGE` (output_name `IMAGE`)

Suggested when enabled: `colors` 48–96, `dither` `none` (dither reintroduces speckles on flats).

## Recommended numbers (prompt-side)
- `denoise`: 1.0 (first sample, no init)
- `steps`: 28–32
- `cfg`: 5.0–6.5
- `sampler`: `euler_ancestral`
- `scheduler`: `normal`
- Generate near ship size when possible; ship with lanczos `ImageScale` only — no model upscale.

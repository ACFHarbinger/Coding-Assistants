# FX-Over-Idle Roster Clips — `block` & `advance` (T187)

**Date:** 2026-11-23
**Author:** `gemini-2` (`agent/cursor`)
**Compositor:** `game/tools/art/fx_over_idle_roster.py` (CPU only — Pillow 4× supersampling + `ffmpeg`/`ogv_encode`, reusing `fx_over_idle.decode_frames` & `fx_over_idle.shift_clamp` without modifying `fx_over_idle.py`).

---

## 1. Selected Idle Base Takes (from T177 Ranking)

| Card | Idle Base Take | Resolution / FPS | FX Treatment | Output `.ogv` (gitignored under `temp/`) | 100% Native Crop Sheet (committed) |
| --- | --- | --- | --- | --- | --- |
| **`block`** | `temp/renders/clips/block/block_shield-guard_idle-breeze_seed42_fast.ogv` *(cleanest T177 take: `recol 6.0`, `drift 2.87`, `loop 8.55`, zero flare)* | `480×640`, `16 fps`, `1.00 s` (`16` frames) | Hexagonal cel shield barrier flash + directional parry spark burst | `temp/renders/clips/block/block_fx_idle-breeze_seed42.ogv` | `game/art/concepts/cards/block-fx-over-idle.crops.png` |
| **`advance`** | `temp/renders/clips/advance/advance_cloak-guard_idle-breeze_seed11_fast.ogv` *(cleanest T177 take: `smear 11`, `recol 16.0`, `loop 10.04`, flare-free blade)* | `480×640`, `16 fps`, `1.00 s` (`16` frames) | Tapered cubic-Bezier crimson/gold cloak-sweep wind trails + blade-edge flash | `temp/renders/clips/advance/advance_fx_idle-breeze_seed11.ogv` | `game/art/concepts/cards/advance-fx-over-idle.crops.png` |

*(Pass `--block-idle` or `--advance-idle` to substitute any alternate idle take, e.g. `seed23`.)*

---

## 2. Measured Pixel Anchors & Frame Timing (`16 fps`, `1.00 s`)

### 2.1 `block` — Shield Barrier Flash & Parry Spark

Measured kite-shield vertices on `480×640` `block_shield-guard_idle-breeze_seed42_fast.ogv`:
`top (122, 134)`, `upper-right (188, 206)`, `mid-right (150, 324)`, `bottom (46, 464)`, `mid-left (28, 336)`, `upper-left (58, 188)`; primary boss impact center `(108, 258)`.

| Frame | Time | FX Layer & Camera Shake |
| :---: | :---: | --- |
| `f00–f02` | `0.00–0.13 s` | Clean living idle anticipation |
| `f03` | `0.19 s` | Crisp cel rim glint sliding along upper-right chamfer `(122, 134) → (188, 206)` at `(145, 160)` |
| `f04` | `0.25 s` | Rim charge reaches upper-right corner `(174, 191)` |
| `f05` | `0.31 s` | Sharp `1.09×` hexagonal cel barrier ring snapping around all 6 shield vertices + emerging white/cobalt parry cross at `(108, 258)` |
| `f06` | `0.38 s` | **Peak impact:** asymmetric white/gold/cobalt 4-point parry star at `(108, 258)`, broken `1.24×` hexagonal shock-arcs, 7 tapered spark needles, `(+3, +1)` braced guard recoil |
| `f07` | `0.44 s` | Dissipating outer `1.38×` shock shards + 5 flying spark needles, `(-1, 0)` settle |
| `f08–f15` | `0.50–0.94 s` | 100% clean uninterrupted idle follow-through (zero residue) |

### 2.2 `advance` — Cloak Sweep Bezier Trail & Rush

Measured anchors on `480×640` `advance_cloak-guard_idle-breeze_seed11_fast.ogv`:
ornate sword crossguard `(100, 344)`, blade tip `(6, 580)`, upper cloak sweep Bezier `(472, 336) → (342, 412) → (186, 444) → (12, 396)`, lower cloak hem Bezier `(456, 496) → (312, 558) → (158, 554) → (14, 494)`.

| Frame | Time | FX Layer & Camera Shake |
| :---: | :---: | --- |
| `f00–f02` | `0.00–0.13 s` | Clean living idle anticipation |
| `f03` | `0.19 s` | Warm gold/white glint on sword crossguard `(100, 344)` + initial speed wisp off trailing cloak hem |
| `f04` | `0.25 s` | Twin needle-tapered crimson/plum/gold anticipation wisps tracing trailing cloak edge & hem |
| `f05` | `0.31 s` | **Sweep launch:** dual razor-thin tapered cubic-Bezier cloak-sweep ribbons (`2–3 px` ivory/gold hot core + crimson cel rim + hairline ink) whipping forward across coat tails |
| `f06` | `0.38 s` | **Peak forward rush:** dual ribbons surge past boots & ornate blade, crisp steel edge streak + 4-point blade-tip flash `(30, 530)`, 6 ember needles, `(-3, 0)` forward lunge punch |
| `f07` | `0.44 s` | Decelerating needle-thin wake tips exiting viewer-left + 4 trailing ember sparks, `(+1, 0)` settle |
| `f08–f15` | `0.50–0.94 s` | 100% clean uninterrupted idle follow-through (zero residue) |

---

## 3. 100% Native-Pixel Crop Verification & Reproduction

Inspected both committed 100% crop sheets (`game/art/concepts/cards/block-fx-over-idle.crops.png` and `advance-fx-over-idle.crops.png`) at native resolution:
- Zero pale floating sheets or blurred blobs; 4×-supersampled cel linework matches the card art's ink weight and palette.
- `block` barrier ring hugs the exact 6 shield vertices on `f05` and bursts crisply off the shield boss on `f06`.
- `advance` ribbons launch directly from the billowing burgundy cloak hem (`f03–f05`), sweep past the ornate blade on `f06`, and clear completely by `f08`.
- Verified both `.ogv` outputs via `ffprobe`: `codec_name=theora`, `480×640`, `16 fps`, `1.00 s`.

Reproduce both `.ogv` clips in ~2 s on CPU:
```bash
python3 game/tools/art/fx_over_idle_roster.py
```

---

## 4. T197 Localized Shield-Raise & Cloak/Sword Warp Variant (`--warp`)

For the moving-limb/prop variant applying `gemini-1` T195's localized C¹ cosine-feathered inverse warp to `block` (shield raise + brace) and `advance` (billowing cloak lift + sword surge), see [`docs/planning/roster-arm-warp.md`](roster-arm-warp.md), the per-character OpenPose-18 lock joint files (`game/tools/art/comfyui/clips/motions/{block,advance}-locked.joints.json`), and the committed 100% native crop sheets (`game/art/concepts/cards/{block,advance}-warp-over-idle.crops.png`). Reproduce both warped `.ogv` clips with `python3 game/tools/art/fx_over_idle_roster.py --warp`.

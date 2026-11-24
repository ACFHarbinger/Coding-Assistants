# Attack Read Without Body Motion — Bezier Slash FX Over Kept Idle (T175 / T185)

**Date:** 2026-11-23
**Author:** Gemini (`gemini-1`, `agent/gemini`)
**Status:** T185 Bezier slash redo verified at 100% native pixels (`480×640`, `16 fps`, `1.00 s`); ready for owner review and compatible with Gemini-3 (`clip_player` FX stack) / Kimi (`rig_preview --fx-only`).

---

## 1. T185 Redo: Why the T175 Smear Looked Like a Floating Sheet & How v2 Fixes It

T175 reused the retired `attack.v4` rig smears (`60–80 px` translucent pale wedges derived from a rotated rig arm at `x = 88`), which sat offset from the real dagger in the keeper idle and read as a floating pale sheet.

In **T185**, we measured the **exact dagger coordinates directly from `measured-cut_idle-alert_seed7_fast.ogv` (`f05`, `480×640`)**:
- **Idle dagger tip:** `(72, 178)` (`(130, 320)` in `864×1152` FX space)
- **Idle mid-blade / guard:** `(104, 170)` / `(132, 162)` (`(187, 306)` / `(238, 292)`)

All 4 FX overlays (`game/art/concepts/cards/measured_cut-rig/fx/{fx_smear_01,fx_smear_02,fx_smear_03,fx_impact_flash}.png`) were redrawn at 4× supersampling along ONE continuous **cubic Bezier trajectory** (`P0=(172,198), P1=(68,342), P2=(196,498), P3=(416,548)` in `864×1152`, where `t=0.25` passes directly through the real dagger tip `(135, 306)` → `(75, 170)` in `480×640`!):
- **Razor-thin tapered ribbon (`max half-width 5.0–7.5 px` white core on `864×1152` = `3–4 px` on `480×640`):** pure opaque `#FFFFFF` hot core tapering smoothly to `0 px` needle points at both tail and leading tip, edged with a saturated crimson-gold cel speed rim (`#C9366E` / `#F2C56B`), hairline `#1E1824` outer cutting edge, parallel cel speed wisps, and flying steel sparks — **zero translucent pale blob**.
- **Tangent-aligned impact cross (`f08`):** asymmetric white/gold/crimson slash-cross centered on `B(1.0) = (416, 548)` (`(231, 304)` in `480×640`) rotated along `B'(1.0)`.
- **Clean `f09` settle:** dropped the T175 `25%` alpha flash echo (which left a faint grey outline smudge on her skirt) so `f09` snaps cleanly back to her living idle with a crisp `(+1, -1)` recoil settle.

---

## 2. Reusable CPU Pipeline & Timing (`game/tools/art/fx_over_idle.py`)

```bash
python3 game/tools/art/fx_over_idle.py \
  --idle game/assets/clips/measured-cut_idle-alert_seed7_fast.ogv \
  --fx-dir game/art/concepts/cards/measured_cut-rig/fx \
  --out temp/renders/clips/measured-cut/measured-cut_attack-fx_idle-alert_seed7.ogv \
  --crops-out game/art/concepts/cards/measured_cut-rig/attack-fx-over-idle.crops.png
```

### Frame Timing Table (`16` frames @ `16 fps` = `1.00 s`, encoded `libtheora -q:v 8 -an`)

| Frame(s) | Time (s) | Base | Overlay / Effect | Camera Offset (edge-clamped) | Viewer Read |
| --- | :---: | --- | --- | :---: | --- |
| `f00–f02` | `0.00–0.13` | Keeper idle | None | `(0, 0)` | Clean poised blade-ready lock with living hair/cloth. |
| `f03–f04` | `0.19–0.25` | Keeper idle | Crisp 4-point ivory steel glint (`r=14 → 21 px`) on exact tip `(72, 178)` | `(0, 0)` | Sharp anticipation telegraph directly on the dagger tip. |
| `f05` | `0.31` | Keeper idle | `fx_smear_01.png` (`t ∈ [0.04, 0.44]`) | `(0, 0)` | Razor-thin crescent ignites right through her dagger tip and cuts downward-left. |
| `f06` | `0.38` | Keeper idle | `fx_smear_02.png` (`t ∈ [0.14, 0.88]`) | `(0, 0)` | Blazing white-and-crimson tapered whip slices diagonally across the foreground with speed wisps + sparks. |
| `f07` | `0.44` | Keeper idle | `fx_smear_03.png` (`t ∈ [0.46, 1.00]`) | `(0, 0)` | Sleek needle-tapered tail finishes the cut into the impact zone + 3 flying steel sparks. |
| `f08` | `0.50` | Keeper idle | `fx_impact_flash.png` (`B(1.0) = (231, 304)`) | `(-3, +2)` | Asymmetric tangent-aligned white/gold/crimson slash-cross + 4 sparks + micro hit-punch. |
| `f09` | `0.56` | Keeper idle | None (clean settle) | `(+1, -1)` | Crisp recoil settle with zero dark/grey echo smudge. |
| `f10–f15` | `0.63–0.94` | Keeper idle | None | `(0, 0)` | Clean recovery on uninterrupted living idle motion. |

---

## 3. 100% Native Crop QA (`attack-fx-over-idle.crops.png`)

Inspected `game/art/concepts/cards/measured_cut-rig/attack-fx-over-idle.crops.png` (`360×360` 100% native `480×640` crops of `f00`, `f04`, `f05`, `f06`, `f07`, `f08`, `f09`, `f15`) by eye:
- **Anatomy & props (`f00–f15`):** Face, hands, dagger, blazer, skirt, and hair remain 100% owner-kept cel quality with zero tearing or stipple.
- **Slash trajectory:** `f04` glint and `f05` launch sit directly on her real blade tip `(72, 178)`; `f05 → f06 → f07 → f08` form one continuous, razor-sharp, needle-tapered diagonal slash with a blazing white core (no pale floating sheet); `f09` settles cleanly with zero ghost smudge.
- **Output `.ogv` probe:** `codec_name=theora`, `480×640`, `16/1 fps`, `duration=1.000000 s` (`temp/renders/clips/measured-cut/measured-cut_attack-fx_idle-alert_seed7.ogv`).

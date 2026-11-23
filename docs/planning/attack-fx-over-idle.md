# Attack Read Without Body Motion — FX Over Kept Idle (T175)

**Date:** 2026-11-23
**Author:** Gemini (`gemini-1`, `agent/gemini`)
**Status:** Verified at 100% native pixels (`480×640`, `16 fps`, `1.00 s`); ready for owner review and for Gemini-3 (T179 `clip_player` live FX overlay stack) / Kimi (T181 `--fx-only` mode).

---

## 1. Why This Path Replaces Cut-Out Body Swings

The 2D cut-out rig is retired for body swings (Sprint 30 decision: even with `8–12 px` collars and tight v4 keys, moving rigid cut-out limbs exposes background-plate seam artefacts and duplicate blade residues). By contrast, our owner-kept Wan 2.2 idle clip (`game/assets/clips/measured-cut_idle-alert_seed7_fast.ogv`, `480×640`, `16 fps`, keep `ts 1795444649`) already has **100% unbroken cel anatomy, crisp dagger/hands, and natural living hair/cloth motion**.

Compositing procedural cel smear crescents + impact flash (`game/art/concepts/cards/measured_cut-rig/fx/`) directly over `16` decoded keeper frames (`1.00 s`) delivers an unmistakable combat attack beat on CPU with **zero body tearing, zero ghost limbs, and zero GPU cost**.

---

## 2. Reusable CPU Pipeline & Timing (`game/tools/art/fx_over_idle.py`)

Command used:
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
| `f03–f04` | `0.19–0.25` | Keeper idle | Crisp 4-point ivory steel glint (`r=16 → 24 px`) on dagger tip | `(0, 0)` | Anticipation telegraph on the blade edge. |
| `f05` | `0.31` | Keeper idle | `fx_smear_01.png` (`100%` alpha, Lanczos `864×1152 → 480×640`) | `(0, 0)` | Upper-to-mid cel slash launch crescent sweeps across poised dagger. |
| `f06` | `0.38` | Keeper idle | `fx_smear_02.png` (`100%` alpha) | `(0, 0)` | Peak wide diagonal cel slash arc — boldest attack silhouette frame. |
| `f07` | `0.44` | Keeper idle | `fx_smear_03.png` (`100%` alpha) | `(0, 0)` | Lower decelerating slash wake along blade exit path. |
| `f08` | `0.50` | Keeper idle | `fx_impact_flash.png` (`100%` alpha) | `(-3, +2)` | Crisp gold/white 4-point impact star + micro hit-punch (edge-replicated, zero black border). |
| `f09` | `0.56` | Keeper idle | `fx_impact_flash.png` (`25%` alpha) | `(+1, -1)` | Soft flash echo + 1-frame recoil settle. |
| `f10–f15` | `0.63–0.94` | Keeper idle | None | `(0, 0)` | Clean recovery on uninterrupted living idle motion. |

---

## 3. 100% Native Crop QA (`attack-fx-over-idle.crops.png`)

Inspected `game/art/concepts/cards/measured_cut-rig/attack-fx-over-idle.crops.png` (`360×360` 100% native `480×640` crops of `f00`, `f04`, `f05`, `f06`, `f07`, `f08`, `f09`, `f15`) by eye:
- **Anatomy & props (`f00–f15`):** Face, eyes, both hands, dagger blade, mustard blazer, navy skirt, and hair remain **100% clean** with zero sleeve slivers, zero ghost limbs, and zero point-cloud stipple.
- **FX alignment:** `f04` glint lands cleanly on her dagger tip; `f05–f07` smear crescents sweep cleanly from above her blade downward-left across the front plane; `f08` impact flash lands cleanly at the bottom of the arc with crisp cel edges.
- **Hit-punch edges (`f08–f09`):** Edge-clamped pixel replication produces zero dark border flashes.
- **Output `.ogv` probe:** `codec_name=theora`, `480×640`, `16/1 fps`, `duration=1.000000 s`, `418 KB` (`temp/renders/clips/measured-cut/measured-cut_attack-fx_idle-alert_seed7.ogv`).

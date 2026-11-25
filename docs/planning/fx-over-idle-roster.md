# FX-Over-Idle Roster Clips — `block` & `advance` (T187)

**Date:** 2026-11-23
**Author:** `gemini-2` (`agent/cursor`)
**Compositor:** `pipeline/src/assets/effects/fx_over_idle_roster.py` (CPU only — Pillow 4× supersampling + `ffmpeg`/`ogv_encode`, reusing `fx_over_idle.decode_frames` & `fx_over_idle.shift_clamp` without modifying `fx_over_idle.py`).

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
python3 pipeline/src/assets/effects/fx_over_idle_roster.py
```

---

## 4. T197 Localized Shield-Raise & Cloak/Sword Warp Variant (`--warp`)

For the moving-limb/prop variant applying `gemini-1` T195's localized C¹ cosine-feathered inverse warp to `block` (shield raise + brace) and `advance` (billowing cloak lift + sword surge), see [`docs/planning/roster-arm-warp.md`](roster-arm-warp.md), the per-character OpenPose-18 lock joint files (`game/tools/art/comfyui/clips/motions/{block,advance}-locked.joints.json`), and the committed 100% native crop sheets (`game/art/concepts/cards/{block,advance}-warp-over-idle.crops.png`). Reproduce both warped `.ogv` clips with `python3 pipeline/src/assets/effects/fx_over_idle_roster.py --warp`.

---

## 5. `--swing-scale` (bigger warp under the effects)

Owner feedback on the measured-cut equivalent: the hand moves far less than the slash effects indicate. `--warp --swing-scale S` multiplies every `rot_deg`, `dx`, `dy` key of the block shield and the advance sword and cloak by `S` (default `1.0`, old output unchanged). The FX tracking (barrier ring, glints, streak, tip flash) uses the same scaled keys. Feather radii, pins and the 0.25 / 0.35 pivot factors are not rescaled, so the fold-free budget of `roster-arm-warp.md` section 2 is exceeded at `2.0` on purpose.

```bash
python3 pipeline/src/assets/effects/fx_over_idle_roster.py --warp --swing-scale 2.0 --only block \
  --block-idle temp/renders/clips/block/block_shield-guard_idle-breeze_seed42_fast.loop.ogv \
  --block-out temp/renders/clips/block/block_warp2_idle-breeze_seed42_x2.ogv \
  --block-crops game/art/concepts/cards/block-warp2-over-idle.crops.png
python3 pipeline/src/assets/effects/fx_over_idle_roster.py --warp --swing-scale 2.0 --only advance \
  --advance-idle temp/renders/clips/advance/advance_cloak-guard_idle-breeze_seed11_fast.loop.ogv \
  --advance-out temp/renders/clips/advance/advance_warp2_idle-breeze_seed11_x2.ogv \
  --advance-crops game/art/concepts/cards/advance-warp2-over-idle.crops.png
```

Measured peak travel in px at `480x640` (shift of a ramp image through the real warp, weights included; peak over the 16 frames):

| Point | `1.0` | `2.0` |
| --- | :---: | :---: |
| block shield boss `(108,258)` | 17.0 (f05) | 32.4 (f05) |
| block shield top `(122,140)` | 13.0 (f05) | 28.1 (f05) |
| block shield bottom `(48,455)` (feather edge) | 16.3 | 21.3 |
| advance wrist `Rwr` | 7.3 (f06) | 13.9 (f06) |
| advance crossguard | 8.2 (f06) | 16.8 (f06) |
| advance blade, lower part `(40,500)` | 14.0 (f06) | 20.6 |
| advance cloak mid `(400,400)` | 23.3 (f06) | 46.7 (f06) |
| advance cloak upper `(340,300)` | 15.6 (f06) | 31.2 (f06) |

Analytic rigid-point travel (weight 1, rest to peak-to-peak between frames) for the blade tip is about 20 px peak at `1.0` and 39 px at `2.0` (up to 65 px peak-to-peak).

Honest flaws seen in the 100% crops (`block-warp2-over-idle.crops.png`, `advance-warp2-over-idle.crops.png`); the owner's eye decides whether the motion is now enough or the artifacts are acceptable:

- block: at f05-f07 the shield lifts about 30 px and its right edge sits tight against the bust; the lower shield tip and the starfield around it show a dark smeared band (feather stretch), and stars near the shield edge streak. The shield is rigid but its bottom rim looks slightly softened. Face, bust and torso are unchanged (pins hold; tested), but the shield overlaps the front thigh more than at `1.0`.
- advance: the lower blade tip and its left edge show horizontal smear lines on f04-f06 (strongest at f04, left border, below the blade). The orange diamond beams and the lava floor behind the cloak and sword wave visibly in the feather zones (wavy diagonal bands, more than at `1.0`). No hole or tear seen, but the right cloak edge is pinned, so the cloak stretches rather than moves there.
- Both: the `.loop.ogv` base idles move on their own, so f00 and f15 are not identical to the stills; the 100 px or so of travel for the cloak hem near the right border is clamped by the pin and is lower than the analytic number.
- Not judged as good: only an eye check on the animated clips can say whether 2.0 reads as the hand following the effects.

---

## 6. advance: hand moves more, effects shorter (`--fx-scale`, `--tight-warp`)

Owner decision: keep the arm/hand warp over the idle, make the hand move more and the slash effects shorter and smaller, so the effects stop promising more motion than the body delivers. Flags (all default to the old behaviour; `advance` only):

- `--fx-scale S` shortens the cloak-sweep ribbons (t span) and thins them, shrinks the glint/tip stars and shortens ember/wake needles. `1.0` is byte-identical to before.
- `--tight-warp` narrows the sword feather (`14..40` instead of `14..44` px) and the cloak feather (`6..26` instead of `8..44` px); multiplies the warp weight by a background guard (bright saturated orange beams/lava are softened out of the weight, Gaussian `5 px`, so they are dragged less; the blade core within `8..14` px of its axis stays fully rigid so it does not kink where it crosses a beam; the cloak gets only 55% of the guard so its edge is not scalloped); releases the right frame pin from `22..4` to `12..3` px so the cloak edge can move. No background is repainted.
- `--cloak-scale S` scales only the cloak and left hand (default: same as `--swing-scale`), so the body can swing at `2.0` without a `47 px` cloak lift.
- `--trail A` (needs `--tight-warp`) mixes the previous frame's pose in at up to opacity `A`, only where the pose changed. A short temporal trail instead of stretching; at `0.25` it is barely visible (mean change `1.4` grey levels at f06), so treat it as optional. At `0.3` with the first tight settings it doubled the blade, which is why it is small.

```bash
python3 pipeline/src/assets/effects/fx_over_idle_roster.py --warp --only advance \
  --advance-idle temp/renders/clips/advance/advance_cloak-guard_idle-breeze_seed11_fast.loop.ogv \
  --advance-out temp/renders/clips/advance/advance_warp3_idle-breeze_seed11.ogv \
  --advance-crops game/art/concepts/cards/advance-warp3-over-idle.crops.png \
  --swing-scale 2.0 --cloak-scale 1.2 --fx-scale 0.6 --tight-warp --trail 0.25
```

Peak travel in px at `480x640` (ramp image through the real warp):

| Point | `1.0` | `2.0` old | `2.0` + cloak `1.2` + tight |
| --- | :---: | :---: | :---: |
| wrist `Rwr` | 7.3 | 13.9 | 13.9 |
| crossguard | 8.2 | 16.8 | 16.8 |
| blade `(40,500)` | 14.0 | 20.6 | 20.6 |
| cloak mid `(400,400)` | 23.3 | 46.7 | 28.3 |
| cloak upper `(340,300)` | 15.6 | 31.2 | 7.2 (guard: orange beam behind) |
| cloak edge `(470,450)` | 8.5 | 13.5 | 29.0 (pin released) |

Effects at `0.6`: ribbons are 60% as long and thin, so the longest streak is about 190 px against the old 330 px; the wrist travels about 14 px and the blade 17 to 21 px, so the effect is still bigger than the hand, only less so.

Flaws in the 100% crops (`game/art/concepts/cards/advance-warp3-over-idle.crops.png`); the owner's eye decides:

- Fixed or reduced against section 5: the horizontal smear lines at the left border and below the blade tip are gone except a short bright streak at the very tip on f04 to f05 (the tip sits at `x = 6`; I tried a left pin and it kinked the blade, so removed it). The big wavy diagonal bands behind the sword are much weaker. The cloak edge moves.
- Still there: where the orange beam passes behind the upper-right cloak, the cloak edge is slightly wavy (about 3 to 5 px) and the beam edge is softly nibbled at f05 to f07. The guard trades hard holes (seen with a stronger guard) against this softness. The beam behind the blade is still dragged a few px in the feather band.
- The blade is a rigid copy, not redrawn; at f05 to f06 its lower third looks a little soft (bilinear remap of a moved sprite).
- The trailing hand/cloak upper region moves less than before because of the guard (7 px at the upper point).
- Not judged as good: only an eye check on the animated clip can say whether the hand now carries the shorter effects.

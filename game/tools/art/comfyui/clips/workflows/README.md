# Wan 2.2 first/last-frame workflow (P1 pilot, #99)

`wan22_flf2v.template.json` is the unmodified ComfyUI gallery template
`video_wan2_2_14B_flf2v` (UI format, fetched 2026-11-22). Nothing in it is edited.
It is not run by any repo tool yet; no clip has been generated with it.

Needs (all downloaded locally 2026-11-22, pinned in `models.lock.json` by T83):
`wan2.2_i2v_{high,low}_noise_14B_fp8_scaled`, `wan_2.1_vae`, `umt5_xxl_fp8_e4m3fn_scaled`,
and for the fast branch `wan2.2_i2v_lightx2v_4steps_lora_v1_{high,low}_noise`.
ComfyUI's own `local_check` on this install: runnable, 0 errors.

Two parallel branches in one graph, each loads its own start and end image:

| Branch | Image nodes | Video node | Samplers | Save node | Steps / cfg |
| --- | --- | --- | --- | --- | --- |
| fast (4-step LoRA) | 62 start, 68 end | 81 `WanFirstLastFrameToVideo` | 57, 58 | 61 | 4 / 1 |
| standard | 80 start, 89 end | 67 `WanFirstLastFrameToVideo` | 84, 87 | 83 | 20 / 4 |

Defaults: 640x640, 81 frames at 16 fps, `SaveVideo` writes an mp4. The engine loads only
Theora `.ogv` (`docs/planning/godot-video-support-check.md`), so every take is converted
with ffmpeg before the metrics run and before `import_path` is set.
Slots to set per take: start/end image, positive prompt (nodes 6 / 90), width/height,
`length`, `noise_seed`, `filename_prefix`. Prompts must pass the stills deny-file guard.

Open before the first take (owner): which branch to use, sizes for the two first stills
(measured_cut is 864x1152 3:4, sparring-kiss is 1152x864), and the owner-go for the first cell.

## I2V runner (`clip_run.py`)

`wan22_i2v.api.json` is the API prompt behind the measured-cut fast takes (the I2V
template expanded as subgraph `129`). `clip_run.py` submits this file. It does not
submit the first/last-frame template above. Plain image-to-video is the route the
owner picked; first/last-frame stays optional.

| Slot | Address | Set to |
| --- | --- | --- |
| start image | `97.image` | the uploaded source still |
| positive prompt | `129:93.text` | the prompt file's `motion` string |
| width, height | `129:98.width`, `129:98.height` | short side 480, other edge a multiple of 16 (864x1152 → 480x640) |
| duration, fps | `129:161.value`, `129:162.value` | the beat's `duration_s` and `fps`; length is the graph's `floor(a * b + 1)` |
| seed | `129:86.noise_seed` | the take seed (the second sampler stays at 0, noise disabled) |
| filename prefix | `108.filename_prefix` | `video/rp_<sheet>_<beat>_seed<N>_<branch>` |
| turbo toggle | `129:131.value` | true for `--branch fast` (4-step LoRA), false for `--branch 20step` |

A real submit needs `--owner-go` and the GPU lock `temp/renders/clips/.gpu.lock`.
`--dry-run` prints these slots and does not take the lock.

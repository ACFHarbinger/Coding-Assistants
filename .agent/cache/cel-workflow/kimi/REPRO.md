# kimi cel-repro competition run — 2026-11-12

Workflow: game/tools/art/comfyui/workflows/cel_repro_kimi.json (copied from
/tmp/cel_repro_template.json; only permitted fields edited, positive_block left empty).

## Outputs (one PNG per example, seeds fixed by the runner)
- temp/renders/compete/kimi/ex02_neon_seed2026111350.png
- temp/renders/compete/kimi/ex03_armor_seed2026111351.png
- temp/renders/compete/kimi/ex05_explosion_seed2026111352.png
- temp/renders/compete/kimi/ex08_beach_seed2026111353.png

## Primary setting changed from the template
- IP-Adapter weight 0.65 -> 0.90 (weight_type stays "style transfer",
  start_at 0.0, end_at 0.85, embeds_scaling "V only"). Stronger pull toward
  the original's glossy finish, palette, and composition.

## Secondary permitted tweaks
- negative_block: appended "flat color, flat shading, poster art,
  ink illustration, muted colors, matte finish" to steer off the failed
  flat-poster finish.
- Canny thresholds 0.3/0.7 -> 0.2/0.6; line-stage ControlNetApply
  strengths 0.5 -> 0.7 (pos and neg) for tighter line/pose adherence.

## Run parameters (same for all four jobs)
- 1024x1344 (3:4), steps 32, cfg 6.5, sampler dpmpp_2m_sde, scheduler karras,
  stages {"ipadapter": true, "line": true}, empty latent, denoise 1.0.
- positive_prefix set per job (glossy anime speculars); avoids the shared
  deep-indigo prefix. No judgement of picture quality is made here.

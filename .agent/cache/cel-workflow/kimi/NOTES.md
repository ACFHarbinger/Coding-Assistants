# kimi slice — style text for the cel workflow

## What I changed

Only the two workflow-level text blocks on an otherwise byte-identical copy of
`character_portrait.v1.json`. No node, segment, stage default, or model change.
The graph still ends in SaveImage; base -> sample -> decode -> ship with
EmptyLatentImage at denoise 1.0, controlnet and refine off by default.

- `positive_block`: added shading tags (was empty in the base).
- `negative_block`: replaced the quality/anatomy list with render-mode bans.

The shared prefix already carries the palette story and the "anime style,
clean crisp line art, cel shaded" sentence; the shared negative already bans
minors and quality failures. I repeated neither.

## Shading facts seen across the ten references (style only)

- Skin and fabric read as two flat tones with one hard boundary; a third
  darker accent tone appears only in deepest fold/shadow areas.
- Shadow shapes have sharp, closed edges; there is no smooth falloff between
  light and shade on figures.
- Figures carry a uniform dark contour line of near-constant weight; interior
  detail lines are thinner but equally crisp.
- Glossy surfaces (vinyl, latex, wet cloth, metal) show small white specular
  shapes with hard edges, not broad soft sheens.
- Eyes carry one or two small bright catchlights near the top of the iris.
- Dappled or reflected light lands as discrete hard-edged light patches on
  skin and cloth, never as a gradient.
- Backgrounds are built from flat color shapes (cloud blobs, building blocks,
  foliage masses) with the same hard edges as the figures.
- No airbrush texture, no painterly blending, no photographic depth blur;
  every edge stays drawn.

## Tokens added and where the trait shows

- `flat color` — 02, 03, 06, 07, 10, 11 (large unmodulated fills on cloth,
  hair, wings, armor, sky).
- `hard-edged shadow shapes` — all ten; the boundary between lit and shadowed
  skin/cloth is a drawn line everywhere.
- `two tone shading` — 04, 07, 08, 09, 10, 11 (skin and denim/swimsuit in two
  flat steps); 02, 03, 05, 06 match with an occasional third accent step.
- `ink contour lines` — all ten; uniform dark outline around every figure and
  prop, thinner interior strokes.
- `crisp specular highlights` — 02, 03, 05, 07, 08, 09, 10, 11 (small sharp
  white shapes on glossy cloth, wet skin, metal, hair).
- `eye catchlights` — 02, 05, 06, 07, 08, 10, 11 (small bright dots in the
  iris; 03 and 09 read shaded or angled away).

## negative_block tokens and why

- `photorealistic`, `3d` — the finish is 2D drawn; pushes away render-look
  surfaces and lighting.
- `soft shading`, `airbrush`, `gradient wash` — the failure mode seen when
  prompt-only iteration drifts toward blended, painterly modeling.
- `blurry` — edges must stay drawn; repeated here even though the shared
  negative also lists it, because edge crispness is the core of this target.

All tokens are unweighted (1.0); nothing above 1.15. No costume, character,
sexual, or nude tags; no bare `heart`.

## Recommended numbers (for the assembler / owner run)

- Sampler settings: keep the prompt file's existing `steps`/`cfg` first; if
  flats come out muddy, raise `steps` toward 30 before touching `cfg` above 7.
- Stay at denoise 1.0 with EmptyLatentImage; do not img2img against any
  reference or draft.
- Keep refine off until a base sheet shows clean two-tone flats; the 0.4
  resample tends to blend shadow edges.
- Whitelisted-but-unneeded nodes (ImageQuantize, RescaleCFG,
  AlignYourStepsScheduler, IPAdapterPreciseStyleTransfer,
  ControlNetApplyAdvanced) were left out; nothing in this slice required
  their input names from object_info.

## Not claimed

No render was run or queued; whether these tags alone reproduce the finish is
open until the owner generates base sheets and judges them against the ten
references.

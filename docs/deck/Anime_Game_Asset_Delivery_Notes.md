# Anime game-asset delivery

## Contents

- 1. Anime game-asset delivery
- 2. An asset is more than an image
- 3. Asset families need different checks
- 4. Card art must survive the frame
- 5. Plan a card family as a visual system
- 6. Sprite anchor: feet must not swim
- 7. Choose animation effort by gameplay value
- 8. Export a sequence before packing
- 9. Sprite atlas: padding is part of the asset
- 10. Alpha cleanup: inspect on several backgrounds
- 11. Backgrounds support the combat read
- 12. VFX: silhouette, timing, then polish
- 13. Godot import: verify the material in context
- 14. Texture memory is not PNG file size
- 15. Layered master → runtime derivative
- 16. Content tiers are packaging metadata
- 17. Human + agent asset QA
- 18. Gate the asset before it enters the build
- 19. Measure accepted assets per studio hour
- 20. Vertical-slice handoff exercise

## 1. Anime game-asset delivery

Project Rogue Play • sprites, cards, UI, backgrounds and VFX

- Readable at game scale
- Editable in the studio
- Predictable in the engine

No realistic images. All visual examples are original vector schematics. Production acceptance belongs to the owner; this deck changes no game data.



## 2. An asset is more than an image

Ship its contract and provenance with the pixels.

- Stable asset ID + content tier
- Dimensions + alpha + pivot
- State / frame naming
- Source, workflow hash and review

Follow the existing manifest/register schema rather than introducing a competing runtime schema. Keep private reference permissions outside public exports.



## 3. Asset families need different checks

Use the existing four workflow families.

- Card art: crop and focal action
- Portrait: expression and identity
- Sprite: feet, outline and alpha
- Background: quiet UI space

Repository workflows: card_art.json, character_card.json, enemy_sprite.json and background.json. New asset categories below are guidance for future work, not roadmap commitments.



## 4. Card art must survive the frame

The checked-in card workflow ships 360 × 576.

- Reserve UI overlay space
- Keep the action in the safe crop
- Test the smallest in-game display
- Keep generated lettering out

360×576 comes from card_art.json description. Confirm actual runtime crop and layout before production. Safe-area boxes here are schematic, not measured scene margins. Text should remain localized engine UI.



## 5. Plan a card family as a visual system

Distinguish function without depending on color alone.

- Attack: directional gesture
- Defense: enclosing shape
- Utility: distinct central symbol
- Maintain common frame and line weight

Illustrative icon grammar, not newly approved card mechanics. Test recognition in grayscale and at final display size. Reuse existing game terminology and translation keys.



## 6. Sprite anchor: feet must not swim

Keep one canvas and one pivot across frames.

- Stable baseline
- Consistent bounding scale
- Padding around moving limbs
- Trim only with offset metadata

Original schematic sprite strip. Independent auto-cropping shifts apparent position unless offsets are preserved. A single fixed canvas is simplest for initial animation.



## 7. Choose animation effort by gameplay value

A deckbuilder can use limited motion effectively.

- Idle: subtle loop
- Action: anticipation and impact
- Hit: short readable response
- UI: purposeful transitions

Animation ideas, not a required state inventory. Avoid separately generating every frame: identity and linework often drift. Paint keyframes or animate approved layered cutouts.

Godot sprite animation: https://docs.godotengine.org/en/stable/tutorials/2d/2d_sprite_animation.html

## 8. Export a sequence before packing

Keep frame order and timing explicit.

- Krita PNG sequence
- Inspect every frame
- Pack or import sequence
- Set timing in SpriteFrames

Krita documents PNG image-sequence export. Godot supports AnimatedSprite2D with individual frames or sprite sheets. Do not assume a video export preserves alpha or provides game-ready frame metadata.

Krita animation export: https://docs.krita.org/en/reference_manual/render_animation.html
Godot sprite animation: https://docs.godotengine.org/en/stable/tutorials/2d/2d_sprite_animation.html

## 9. Sprite atlas: padding is part of the asset

Protect neighbors when filtering and scaling.

- Consistent cell size
- Transparent margin
- Extruded edge colors when needed
- Review zoomed-out atlas sampling

Schematic atlas with visible gutters. Padding/extrusion requirements depend on filtering, mipmaps and packing. Test final engine sampling rather than assuming a universal gutter size.

Godot image import: https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_images.html

## 10. Alpha cleanup: inspect on several backgrounds

A transparent preview alone can hide edge defects.

- Dark background
- Light background
- Saturated background
- Final battle scene

AI background removal can remove hair strands, accessories and weapon gaps. Review masks manually. Transparent RGB edge colors and alpha conventions can produce fringes; test the actual renderer.

Godot image import: https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_images.html

## 11. Backgrounds support the combat read

Separate decorative interest from gameplay focus.

- Foreground accents at edges
- Midground behind characters
- Low-contrast UI zones
- Palette tied to character contrast

Original stylized background diagram. Do not generate baked-in interface text, indicators or interactive props. If parallax is used, paint hidden areas behind layers.



## 12. VFX: silhouette, timing, then polish

Keep impact readable without obscuring state.

- Anticipation cue
- Single strong impact shape
- Short decay
- Return to neutral

Illustrative timing strip, not a measured effect sequence. Avoid excessive flashes and clutter. Keep visual effects presentation-only; combat results come from rules_core.



## 13. Godot import: verify the material in context

Match sampling to the actual art style.

- Smooth anime: test linear filtering
- Pixel art: nearest when intended
- Mipmaps: test scaled-down assets
- Compression: inspect edges and gradients

Godot 4 CanvasItem controls texture filtering; it is not simply the old Godot 3 import filter checkbox. Avoid treating anime as automatically pixel art. Verify against the repository-pinned engine version.

Godot image import: https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_images.html

## 14. Texture memory is not PNG file size

Uncompressed RGBA8 example; excludes overhead.

- 2048² × 4 bytes = 16 MiB
- 4096² × 4 bytes = 64 MiB
- Full mip chain adds about one third
- Compression and residency change totals

Calculated illustration. Actual GPU use depends on format, alignment, texture compression, mip levels and which textures are resident. A small compressed file on disk can expand substantially in memory.

Godot image import: https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_images.html

## 15. Layered master → runtime derivative

Keep source edits separate from imported game files.

- KRA / XCF source
- Reviewed PNG derivative
- Manifest + import settings
- Godot scene inspection

Suggested handoff boundary. Never flatten the only source. Keep asset IDs stable so regenerated artwork does not change gameplay references.



## 16. Content tiers are packaging metadata

This course and all teaching examples are T0.

- T0: clean prototype assets
- T1: suggestive project tier
- T2: restricted optional content
- No silent fallback across tiers

Tier names are defined in docs/DOCUMENTATION_STANDARDS.md. This deck contains no explicit images or generation instructions. Verify actual packaging checks before claiming release readiness. All character production should use approved adult designs.



## 17. Human + agent asset QA

Automate objective checks; reserve art acceptance for people.

- Agent: dimensions, names, hashes
- Agent: contact sheets and missing frames
- Human: identity, silhouette and tone
- Human: approval in gameplay context

Suggested QA split. A VLM may help flag candidate defects but cannot certify adult status, consent or artistic quality. Keep reference permissions documented.

Krita MCP bridge: https://github.com/thuanlm215/krita-mcp
GIMP MCP bridge: https://github.com/tifyr/gimp3-mcp

## 18. Gate the asset before it enters the build

A candidate is not an approved game asset.

- Technical: opens, alpha, dimensions
- Visual: consistent and readable
- Provenance: source and model recorded
- Integration: correct scene and tier

Use existing repository validators and registration paths. No runtime import or asset approval was executed by this documentation task.



## 19. Measure accepted assets per studio hour

Count the cleanup and integration time.

- Render time
- Paintover time
- Import and QA time
- Accepted assets / total hours

Metric proposal, not measured productivity. Compare equivalent briefs and include rejected candidates. Prefer a smaller coherent set over a larger inconsistent one.



## 20. Vertical-slice handoff exercise

Deliver a coherent miniature set.

- One character portrait
- One card illustration
- One anchored sprite sequence
- One gameplay background

Workshop scope suggestion; not a change to the project roadmap. Include source files, export settings, workflow IDs, model hashes and unresolved defects. Review in the actual game camera.



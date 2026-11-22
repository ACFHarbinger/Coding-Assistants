# Animation Approach Decision Draft (`#100` / P3-2)

**Status:** Draft proposal for the owner (Sprint 15, T86). No tools installed, no rigs edited, no clips generated.
**Sources:** `docs/planning/video-assets-roadmap.md` (§2 decisions 8–10, 25, 27; Phase 3 `#103`/`#100`), `docs/planning/godot-video-support-check.md` (P0-4 / `#98`), `docs/design/guides/image_gen/short_ai_animations_guide.md` (§6.2), and `docs/design/guides/image_gen/ai_game_asset_creation_guide.md` (§6.6, §9).

---

## 1. Plain-language summary

We need to choose how characters move in-engine (breathing, blinking, hair and cloth sway, and expression swaps) once Phase 2 lands the first static sprite in the card browser (`#105`).

In Phase 0 (Decision 27 / `#111`), the manifest draft temporarily defined `sprite_frames` as **a single looping `.ogv` video**, with a note to **revisit that choice under `#100`** once we check what the rig actually needs. Now that P0-4 (`#98`) confirmed Godot 4.7.2 only plays **Ogg Theora (`.ogv`)** natively, there is a critical visual difference between the options:

- **Theora (`.ogv`) has no transparency (alpha channel).** It can only play an opaque rectangle (great for full-frame scene clips or full-bleed card frames that carry their own background), not a cut-out character standing over a separate battle room or UI panel unless you add a custom alpha-matte shader. It also uses lossy compression that softens flat anime cel outlines and bands dark indigo grounds.
- **Godot `Skeleton2D` (a built-in 2D cutout rig)** moves layered PNG pieces of the locked illustration with bones and soft mesh bends. It keeps **true transparency**, **sharp cel line art**, **tiny file size**, and lets us **swap our 6 locked ComfyUI expression faces** live on top of the moving body without re-rendering separate videos.

**Plain-language jargon key:**
- **Alpha channel / transparency:** the invisible background around a cut-out character sprite so she can stand in front of any room or UI panel.
- **`Skeleton2D` + `Polygon2D`:** Godot's built-in 2D bone and mesh system. Each cut-out part (head, torso, hair, coat tails, arms) is a flat texture piece wrapped in a mesh that bends smoothly as bones rotate.
- **`SpriteFrames` / `AnimatedSprite2D`:** Godot's flipbook player — plays a sequence of separate PNG images (or a packed sprite sheet) one frame after another.
- **`.ogv` (`VideoStreamTheora`):** the only built-in video format Godot 4.7.2 decodes natively (CPU-decoded, lossy, no transparency).

---

## 2. Comparison of options

| Criterion | Option A: Godot `Skeleton2D` cutout rig **(Recommended)** | Option B1: Single looping `.ogv` (`VideoStreamPlayer`, Decision 27 default) | Option B2: PNG frame sequence (`SpriteFrames` / Live2D frame export) | Option C: Spine 4.3 (`spine-godot`, fallback only) |
| --- | --- | --- | --- | --- |
| **Transparency (cutout over any room/UI)** | **Native lossless RGBA** | **No native alpha** (opaque rectangle only; requires a side-by-side alpha-matte shader hack) | **Native lossless RGBA** | **Native lossless RGBA** |
| **Visual fidelity to locked still** | **Highest** — moves original locked pixels; linear filter keeps cel lines crisp (watch mesh bends at joints) | **Medium–Low** — lossy Theora softens cel outlines and bands dark backgrounds | **High** — crisp pixels, no video compression | **Highest** — best mesh/IK/physics curves for hair and cloth |
| **Live expression swaps (6 ComfyUI faces)** | **Native** — swap face overlay layer in `AnimationPlayer` at zero extra video cost | **No** — needs 1 separate `.ogv` per expression (6× files per character) | **Heavy** — needs separate frame sets or an overlay node | **Native** — skin/slot swaps in Spine |
| **File & memory footprint (at 36 launch characters)** | **Tiny** (~1–3 MB layered PNGs + small scene per character) | **Medium–Large** (~2 MB per 6s 480p `.ogv` × expressions × 36 chars; CPU decode load) | **Very large VRAM** (48 frames at `864×1152` RGBA ≈ 190 MB uncompressed unless downscaled) | **Tiny** (atlas PNG + binary `.skel`) |
| **Upfront labour per character** | **Medium** — manual Krita layer split + repaint occluded joints (`#103`) + bone/weight setup | **Low** if generated from a video clip, **high** if fixing I2V drift frame-by-frame | **Medium–High** — requires Live2D/Krita authoring + export | **Medium** — same Krita PSD split, faster rigging than `Skeleton2D` |
| **Extra licences / dependencies** | **None** (built into Godot 4.7.2) | **None** (`ffmpeg` encode only) | Live2D export: none if shipping frames only (editor licence for authoring) | **Commercial Spine licence required** to distribute `spine-godot` |

---

## 3. Impact on Decision 27 (`sprite_frames` = single looping `.ogv`)

Decision 27 (`#111`) set `sprite_frames` to a single looping `.ogv` with an explicit note to revisit under `#100`. Based on P0-4 (`godot-video-support-check.md`) and the table above, we recommend splitting the two jobs cleanly:

1. **Keep single looping `.ogv` (`kind: "clip"`, `loop: true`)** for **full-frame opaque presented scenes** (story beats, romance beats, boss intros, or full-bleed card-art loops that carry their own background).
2. **Use `Skeleton2D` scenes (`kind: "rig"` or Godot `.tscn` referenced via `import_path`)** as the default for **cutout character idles** (card browser, combat stance idles, dialogue portraits with swappable expression overlays).
3. **Reserve PNG `SpriteFrames`** only for small transparent flipbooks (e.g. Phase 4 battle VFX slashes/sparks) or if the owner explicitly chooses Live2D frame exports after the `Skeleton2D` pilot.

---

## 4. Proposed Phase 3 pilot plan (`#103` → `#100`)

Before touching any scene or rig, here is the plain-language plan for the one-character pilot on the owner's `#109` first-sprite picks (`character-1/teasing-locked.jpg` and `elite-2/nightshade-draft.jpg`):

1. **Pick one pilot character after `#105`:** Between the two `#109` picks, `character-1/teasing-locked.jpg` is already locked and has all 6 passing ComfyUI expression faces (`character-1`), while `elite-2/nightshade-draft.jpg` has a pure black ground (easier cutout) but still has the open Art Bible §3.10 lime-green drip retint and pouring-liquid chest overlap. We recommend running `#103`/`#100` on whichever character wins the `#105` card-browser visual check (leaning `character-1/teasing-locked.jpg` once its corridor background is cleanly masked, or `character-1/neutral-locked.jpg` if the owner wants the simplest standing silhouette).
2. **Manual Krita split (`#103`):** Cut into ~8–10 clean RGBA layers (`back_hair`, `coat_back`, `legs`, `torso`, `left_arm`, `right_arm`, `head_base`, `face_overlay`, `front_hair`, `hat/accessories`), repainting hidden areas behind hair, shoulders, and coat edges so small rotations never open gaps. Keep the layered `.kra` file as provenance.
3. **Godot `Skeleton2D` idle (`#100`):** Build a minimal 4-second looping idle (`breathing` chest/shoulder rise, subtle `head` tilt, gentle `hair`/`coat` sway, `blink` / `eyes_closed` swap) in `AnimationPlayer`, test swapping 2–3 locked ComfyUI expression face overlays, and view it at real `1280×720` player size under the new linear texture filter (`#115`).
4. **Owner review gate:** The owner watches the live idle in Godot and decides:
   - **Accept `Skeleton2D`** as the character standard, OR
   - **Escalate to Spine 4.3** (requires explicit owner-go + Spine licence) only if `Skeleton2D` mesh weights cannot keep hair/cloth bends clean, OR
   - **Switch to looping `.ogv` / PNG `SpriteFrames`** if rigging labour outweighs live expression swaps and transparency.

---

## 5. Questions for the owner

1. **Revisit Decision 27 (`sprite_frames` = looping `.ogv`)?**
   - **Options:** (a) Use `Skeleton2D` for transparent character idles and keep looping `.ogv` strictly for full-frame opaque scene/card loops; (b) Try a looping `.ogv` idle first (accepting no native transparency or adding an alpha-matte shader); (c) Use lossless PNG `SpriteFrames` for character idles.
   - **Recommendation:** **(a)** — avoids Theora's lack of alpha and cel-line softness on cutout characters, keeps file sizes small at 36 characters, and unlocks live ComfyUI expression face overlays.
2. **Which character for the Phase 3 `#103`/`#100` rig pilot?**
   - **Options:** (a) Decide after `#105` shows `character-1/teasing-locked.jpg` and `elite-2/nightshade-draft.jpg` in the card browser; (b) Lock `character-1/teasing-locked.jpg` now; (c) Use `character-1/neutral-locked.jpg` for the simplest first rig.
   - **Recommendation:** **(a)** — `#105` will immediately show which cutout looks cleanest in-engine before investing Krita repaint time.

---

## 6. Head-to-Head `#100` Rig Candidate Note: `teasing-locked` vs `nightshade-draft` (Sprint 17, T97)

Comparing the owner's two `#109` first-sprite picks specifically for the Phase 3 manual Krita layer split (`#103`) and Godot `Skeleton2D` rig (`#100`) — using our 1:1 inspection crops (`temp/renders/shortlists/t77/sprite_rig_crops.png`):

| Criterion | `character-1/teasing-locked.jpg` **(Better `Skeleton2D` rig candidate)** | `elite-2/nightshade-draft.jpg` (Easier `#105` static cutout; harder rig) |
| --- | --- | --- |
| **Lock & cast status** | **Locked** (`ai-register.csv` row `54`), playable demo lead, **6 passing ComfyUI expression faces** (`character-1`) ready to test as swappable face overlays (`#100` requirement). | `owner_approved_draft` (row added in T90, not locked); open Art Bible §3.10 `TODO(owner)` on retinting lime-green drips to violet/cobalt/amber. |
| **Alpha cutout (`#105`)** | Harder than Nightshade: warm palace-corridor background with vertical mouldings/candelabra needs careful `BiRefNet` + Krita edge cleanup. | Easier static cutout: pure black ground + bright white lab coat gives a fast `BiRefNet` mask (only dark forest-green hair edges need 1:1 fringe cleanup). |
| **Part split & `Skeleton2D` motion (`#103`/`#100`)** | **Cleaner to rig:** solid cel clothing/anatomy boundaries (cap, short hair, blue shrug, bandeau, shorts, boots) with **zero fluid or translucent props crossing the torso**. Repainting occluded skin/hair behind her raised right arm and left hip hand is standard one-time Krita prep. | **Fragile to rig:** a **pouring translucent purple liquid stream** connects her raised glass flask directly across her collarbone and chest — rotating or breathing her right arm shears the liquid stream unless it is painted out and rebuilt as a separate VFX layer. |

**Recommendation for `#100`:** Use **`game/art/concepts/character-1/teasing-locked.jpg`** as the Phase 3 `Skeleton2D` rig candidate (locked playable protagonist, clean solid parts, 6 expression overlays ready); keep `elite-2/nightshade-draft.jpg` for the `#105` static card-browser cutout comparison only (unless the owner prefers `character-1/neutral-locked.jpg` for an even simpler arms-at-sides first rig).

# Atlas buildings: GLB discovery, LODs, previews

The Atlas street scene (`../scene/scene_viewport.*`) and the building viewer
(`atlas_building_viewer.*`) read local `.glb` / `.gltf` files only. They never
start Blender or ComfyUI.

## Where models are found

For each region, folders are scanned in this order. The first folder that has a
building id wins it.

| order | folder | provenance pill |
|---|---|---|
| 1 | `$RP_ATLAS_MODELS_DIR/<region>/` (dev override, only when set) | `staged preview (RP_ATLAS_MODELS_DIR, not for game/)` |
| 2 | `<repo>/game/art/models/atlas/<region>/` | `repo-tracked (cleared)` |
| 3 | `$ROGUE_PLAY_DATA/atlas/models/<region>/` | `nc_internal_only (not for game/)` |

Inside a folder, a building is either flat, `<id>.glb`, or nested,
`<id>/<id>.glb`. When both exist in the same folder, the flat file wins.
LODs sit beside LOD0 as `<id>_lod1.glb` and `<id>_lod2.glb`. Stats are read from
the first of `<id>.stats.json`, `<id>_stats.json`, `stats.json` or
`scene_stats.json` in the same folder.

## Previewing staged models: `RP_ATLAS_MODELS_DIR`

Point the variable at a root that uses the same `<region>/...` layout. The
dashboard then shows those models without copying anything into the data dir:

```bash
RP_ATLAS_MODELS_DIR="$PWD/temp/renders/models/atlas" \
  ./dashboard/build/debug/rogue_play_dashboard --screen atlas
```

The variable is read when the scene viewport or the viewer window is created.
If it does not name an existing directory, it is ignored. Buildings the override
does not have still come from the repo or the data dir.

## Footprints in the street scene

Each building in the scene stands on a footprint (east × south × height, in
metres) centred on its `world_uv` position. The footprint comes from the first
of these that is available:

| order | source | HUD label |
|---|---|---|
| 1 | the mesh bounds of the building's GLB: LOD0, grown to cover `_lod1` / `_lod2` where a coarser level sticks out (exact) | `mesh` |
| 2 | `footprint_metres` `[x, z]` and `height_metres` from the model's `stats.json`, when discovery found the GLB but the mesh reader cannot produce bounds (e.g. no meshes), or the bounds were rejected as implausible | `stats` |
| 3 | the per-kind table `footprint_for_kind` (no model; box fallback), or the footprint a caller passed to `set_sites` | `kind` |

Discovery only lists a GLB whose header probes fine. A truncated or half-written
GLB (for example one another agent is still exporting) is skipped there, so its
`stats.json` is never read: the site falls back to the same id in a
lower-precedence root (repo, then data dir) or, failing that, to the kind table.

Only a stats file that belongs to that one model is used: `<id>.stats.json`,
`<id>_stats.json`, or a plain `stats.json` inside the nested `<id>/` folder. A
`stats.json` shared by a flat region folder is ignored for sizing. When the file
names its subject, that wins: a `building_id` must equal the GLB stem, and a
plain `stats.json` with only a `region_id` equal to the stem is the region-wide
file beside a flat model named after its region, so it is ignored too.

Mesh or stats sizes above 250 m on any axis (`kMaxModelExtentM`, about a 100×
unit slip) are rejected: the model is drawn as its box, a `qWarning` names it,
and the HUD adds `1 model too big (box)`.

A site's yaw turns the footprint: quarter turns swap east and south, and other
angles use the rotated bounding box.

### Ground and height

The generators put the ground at model `y = 0` (stats.json: "base underside at
y=0") and some sink a rock or basalt skirt below it (annex compound, sparring,
alchemist villa: 1.2-1.5 m). `model_ground_y` keeps such a skirt buried: when
the model straddles `y = 0` with at most a quarter of its height below, model
`y = 0` goes on the street. A model wholly above `y = 0` drops onto the street,
and one centred on its origin stands on its lowest point. The footprint height
is measured from that ground up, so it matches `height_metres`. Triangles wholly
below the street are not drawn.

### Drawn 1:1

Meshes are always drawn 1:1. Nothing is scaled to fit. Every LOD goes through
the same `model_placement` (bounds centre on the site, ground on the street,
yaw), so what is drawn is exactly the footprint box. The overlap check uses the
same footprints with 0.5 m clearance (`kOverlapPaddingM`). If two footprints
come closer than that, the HUD says so on its third line, for example
`1 overlap: a/b 3.2 m`, a `qWarning` names every pair, and both models are still
drawn at full size. The line lists as many pairs as fit the viewport width and
counts the rest (`+1 more`).

The same HUD line counts the sources, for example
`footprints 3 mesh · 0 stats · 0 kind`.

The kind table holds rounded sizes of the current model generation, such as
harbour town 30 × 28 × 13 m and citadel 38 × 42 × 37 m. It is only a fallback
and does not need updating when a model changes size.

### Layout order

Every change of location, sites or model roots runs these steps in order:

1. Place the sites from `world_uv`.
2. Work out the footprints (mesh, then stats, then kind).
3. Report overlaps.
4. Build the surroundings around the final footprints.
5. Recompute the home framing. Entering a location applies it; Reset returns
   to the latest one, so a model-root change is not undone by Reset.

The street corner is a 20 × 20 m pad with pavement, curb, lamp, crates and a
drain. It stays at the entry point unless that would touch a footprint. In
that case it moves to the nearest free spot, trying south first, toward the
default camera.

Paths run from the pad edge toward nearby buildings and stop 0.5 m short of
the wall. A path that would cross another building is dropped.

The default framing fits the pad and the buildings near the entry point at
their real size, with an 8 % margin on every side. If they cannot all fit
before 100 m (the scene exits to the map at 110 m), the farthest buildings are
dropped; if even the pad and the nearest building cannot share a view (an entry
50-110 m from it), that building is framed alone, whole.

The Walk camera starts on the street-corner pad, which is clear of every
footprint. A Walk deep link stores its eye position (`wx`, `wz`); a stored
position inside a footprint is moved to the pad.

Buildings and standing props share one painter's order (`painter_order`): for
two ground boxes with a gap between them, the one on the eye's side of the gap
is drawn last. So a lamp in front of a facade stays visible and one behind it is
hidden. The pad and paths are drawn first and building labels last.

The code is in `../scene/scene_placement.*`: `resolve_footprint`,
`model_ground_y`, `model_placement`, `find_overlaps`, `build_surroundings`,
`frame_scene`, `walk_start_position` and `painter_order`.

The scene loads the entered region's buildings only. Overlaps across regions are
checked by `atlas_scene_core_tests` (measured fixture, every region together)
and by the capture run below (live models); the closest cross-region pair is
about 77 m apart.

## LOD choice in the street scene

The scene picks the level from the camera's distance to the building centre:

- LOD0 below `max(40 m, 4.5 × radius)`
- LOD1 below `max(100 m, 8 × radius)`
- LOD2 beyond that

The wider LOD0 range keeps a building framed on entering on its full mesh. The
building viewer keeps the default of `3 × radius`.

The zoom tier sets a floor: at Street level the scene never draws LOD0. If the
chosen file is missing, the nearest finer level is used, and failing that, the
nearest coarser one.

A building with no readable GLB keeps the box-and-roof fallback, sized by its
footprint. The code is in `atlas_building_mesh.*` (`choose_lod`) and
`../scene/scene_placement.*` (`scene_glb_lod`, `kSceneLodDistances`).

## Screenshots without a window

Both GUI smoke tests take captures when `RP_CAPTURE_SCREENSHOTS_DIR` is set.
They read the real data dir but never write to it.

- The scene test works with `QT_QPA_PLATFORM=offscreen`. It enters every
  building in every region that has models in the data dir or in
  `$RP_ATLAS_MODELS_DIR`. For each one it saves the default framing at Scene
  and Street level, a close orbit, an eye-level view past the street lamp
  (`_lamp_low`), a Walk link at its `world_uv` (`_walk_link`) and an entry 90 m
  south of it (`_entry90s`), plus `hud_overlap_960.png` with three models pushed
  together. It prints each building's footprint source and size, and fails the
  run if a building is clipped on entering, a prop sits in a footprint, a model
  is not drawn 1:1 inside its footprint, a Walk eye starts inside a building, or
  any footprints overlap with every region loaded together:

  ```bash
  QT_QPA_PLATFORM=offscreen \
  RP_ATLAS_MODELS_DIR="$PWD/temp/renders/models/atlas" \
  RP_CAPTURE_SCREENSHOTS_DIR=/tmp/scene_caps \
    ./dashboard/build/debug/screens/atlas/scene/atlas_scene_gui_smoke_test
  ```
- The viewer needs a GL context, because Qt Quick 3D draws nothing on the
  `offscreen` platform. Run it under a private Xvfb with
  `QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1`, which renders on the CPU with
  llvmpipe.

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
| 1 | the LOD0 mesh bounds of the building's GLB (exact) | `mesh` |
| 2 | `footprint_metres` `[x, z]` and `height_metres` from the model's `stats.json`, when the GLB is found but cannot be read | `stats` |
| 3 | the per-kind table `footprint_for_kind` (no model; box fallback) | `kind` |

Only a stats file that belongs to that one model is used: `<id>.stats.json`,
`<id>_stats.json`, or a plain `stats.json` inside the nested `<id>/` folder. A
`stats.json` shared by a flat region folder is ignored for sizing.

A site's yaw turns the footprint: quarter turns swap east and south, and other
angles use the rotated bounding box.

Meshes are always drawn 1:1. Nothing is scaled to fit. The overlap check uses
the same footprints with 0.5 m clearance (`kOverlapPaddingM`). If two
footprints come closer than that, the HUD says so, for example
`1 overlap: a/b 3.2 m`, a `qWarning` names the pair, and both models are still
drawn at full size.

The HUD status line also counts the sources, for example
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
5. On entering a location, set the camera framing.

The street corner is a 20 × 20 m pad with pavement, curb, lamp, crates and a
drain. It stays at the entry point unless that would touch a footprint. In
that case it moves to the nearest free spot, trying south first, toward the
default camera.

Paths run from the pad edge toward nearby buildings and stop 0.5 m short of
the wall. A path that would cross another building is dropped.

The default framing fits the pad and the buildings near the entry point at
their real size, with an 8 % margin on every side. Reset returns to that
framing. The code is in `../scene/scene_placement.*`: `resolve_footprint`,
`find_overlaps`, `build_surroundings` and `frame_scene`.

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
  and Street level and a close orbit. It also prints each building's footprint
  source and size, and the overlap result with every region loaded together:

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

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

## LOD choice in the street scene

The scene picks the level from the camera's distance to the building centre:

- LOD0 below `max(40 m, 3 × radius)`
- LOD1 below `max(100 m, 8 × radius)`
- LOD2 beyond that

The zoom tier sets a floor: at Street level the scene never draws LOD0. If the
chosen file is missing, the nearest finer level is used, and failing that, the
nearest coarser one.

A building with no readable GLB keeps the box-and-roof fallback. Meshes keep
their real size in metres unless they are larger than the placed footprint;
then they are scaled down uniformly to fit, because placement and the overlap
checks use that footprint. The code is in `atlas_building_mesh.*`
(`choose_lod`) and `../scene/scene_placement.*` (`scene_glb_lod`).

## Screenshots without a window

Both GUI smoke tests take captures when `RP_CAPTURE_SCREENSHOTS_DIR` is set.
They read the real data dir but never write to it.

- The scene test works with `QT_QPA_PLATFORM=offscreen`.
- The viewer needs a GL context, because Qt Quick 3D draws nothing on the
  `offscreen` platform. Run it under a private Xvfb with
  `QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1`, which renders on the CPU with
  llvmpipe.

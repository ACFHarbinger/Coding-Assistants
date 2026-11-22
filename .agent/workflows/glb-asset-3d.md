# Workflow: 3D asset to `.glb`

1. Source `.blend` under `game/art/models/<name>/` (create the folder); script that builds or fixes it lives beside it as `build_<name>.py` so it is reproducible headless (`skills/blender`).
2. Export `.glb` (embedded textures, transforms applied) next to the source; check size and `file`.
3. Look at it in the dashboard Review screen (3D viewer); note triangle count and bounding box in the register row.
4. Licence/provenance row; draft status until the owner promotes it.
5. Do not commit renders or Godot import caches.

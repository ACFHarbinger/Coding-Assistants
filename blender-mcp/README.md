# blender-mcp

Headless Blender MCP server (`stdio` transport via `FastMCP`) for 3D scene inspection, Godot-ready GLB/glTF export, single & turntable preview rendering, controlled Blender Python scripting, and starter blockout scenes.

## Binary Discovery (`AGENTS.md §6`)

Version numbers are never hardcoded. `blender-mcp` locates Blender in order:

1. `BLENDER_BIN` environment variable (if set and executable)
2. Latest version matching `~/Downloads/Apps/blender-*-linux-x64/blender`
3. `blender` on `PATH`

## Run & Test

```bash
# Run MCP server over stdio
uv run --directory mcp/blender-mcp python src/blender_mcp/server.py

# Run test suite (unit tests + live headless Blender smoke tests)
uv run --directory mcp/blender-mcp pytest
```

## Tools

| Tool | Purpose |
| --- | --- |
| `health` | Server health, located Blender binary, version, capabilities, and tool list (fast `--version` check by default; optional `probe_engines=True`). |
| `blender_info` | Full Blender environment report including EEVEE/Workbench/Cycles availability and detected Cycles CPU/GPU devices. |
| `inspect_blend` | Headless inspection of a `.blend` file: scenes, objects, mesh vertex/polygon/triangle/UV/shape-key stats, armatures/bones, materials, actions, cameras, and collections. |
| `export_glb` | Export `.blend` (or convert `.fbx`/`.obj`/`.glb`/`.gltf`) to `.glb`/`.gltf` with Godot-friendly options (`apply_modifiers`, `y_up`, `export_animations`, `draco_compression`, `image_format`, `selected_objects`). |
| `render_preview` | Headless render 1-angle or N-angle turntable PNGs of `.blend`/`.glb`/`.gltf`/`.fbx`/`.obj` with `PERSP` or `ORTHO` camera, optional transparent RGBA background, auto-framing, auto 3-point lighting, and explicit render engine (`BLENDER_EEVEE`, `CYCLES` with `CPU`/`GPU`, or `BLENDER_WORKBENCH`). |
| `run_blender_script` | Execute an inline Python script or `.py` file headless against an optional `.blend` file with CLI args, timeout, traceback detection, and automatic JSON output capture (`JSON_OUTPUT:<json>` or final JSON line). |
| `create_primitive_scene` | Create a starter `.blend` scene with camera, optional 3-point lighting, primitive mesh (`cube`, `uv_sphere`, `ico_sphere`, `cylinder`, `cone`, `torus`, `monkey`, `plane`, `none`), optional ground plane, and optional reference image Empty. |

## Notes

- All tools return JSON-serializable dicts with `ok: bool` (and `error: str` on failure) and cap stdout/stderr tails to keep payloads compact.
- `CYCLES` previews default to `cycles_device="CPU"` to avoid contending with GPU locks held by other art tools; pass `cycles_device="GPU"` when GPU rendering is desired.

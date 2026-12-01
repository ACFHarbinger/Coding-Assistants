"""Headless Blender MCP server (stdio via FastMCP).

Provides practical tools for 3D modelling, rigging inspection, Godot-ready GLB
export, single/turntable preview rendering, controlled headless scripting, and
starter scene blockout.

Binary discovery follows AGENTS.md §6: never hardcode version numbers.
Override via ``BLENDER_BIN`` or glob ``~/Downloads/Apps/blender-*-linux-x64/blender``.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

logging.basicConfig(stream=sys.stderr, level=logging.WARNING)
logger = logging.getLogger("blender-mcp")

SERVER_NAME = "blender-mcp"
JSON_SENTINEL = "__BLENDER_MCP_JSON__:"
MAX_OUTPUT_TAIL = 4000

VALID_ENGINES = ("BLENDER_EEVEE", "CYCLES", "BLENDER_WORKBENCH")
VALID_EXPORT_FORMATS = ("GLB", "GLTF_SEPARATE", "GLTF_EMBEDDED")
VALID_IMAGE_FORMATS = ("AUTO", "JPEG", "WEBP", "NONE")
VALID_EXPORT_MATERIALS = ("EXPORT", "PLACEHOLDER", "NONE")
VALID_CAMERA_TYPES = ("PERSP", "ORTHO")
VALID_CYCLES_DEVICES = ("CPU", "GPU")
VALID_PRIMITIVES = (
    "cube",
    "uv_sphere",
    "ico_sphere",
    "cylinder",
    "cone",
    "torus",
    "monkey",
    "plane",
    "none",
)
SUPPORTED_IMPORT_EXTS = (".blend", ".fbx", ".obj", ".glb", ".gltf")

TOOL_NAMES = [
    "health",
    "blender_info",
    "inspect_blend",
    "export_glb",
    "render_preview",
    "run_blender_script",
    "create_primitive_scene",
]

CAPABILITIES = [
    "inspect_blend",
    "export_glb",
    "render_preview",
    "run_blender_script",
    "create_primitive_scene",
]

mcp = FastMCP(SERVER_NAME)


# ---------------------------------------------------------------------------
# Binary discovery & helpers
# ---------------------------------------------------------------------------


def _version_sort_key(path: Path) -> list[tuple[int, int | str]]:
    """Natural/version sort key matching ``sort -V`` semantics."""
    parts = re.split(r"(\d+)", str(path))
    key: list[tuple[int, int | str]] = []
    for part in parts:
        if part.isdigit():
            key.append((0, int(part)))
        else:
            key.append((1, part))
    return key


def find_blender_binary(
    apps_dir: Path | None = None,
    env_override: str | None = None,
) -> str | None:
    """Locate the Blender executable without hardcoding version numbers.

    Resolution order:
    1. ``env_override`` or ``BLENDER_BIN`` environment variable.
    2. Latest version matching ``~/Downloads/Apps/blender-*-linux-x64/blender``.
    3. ``blender`` on ``PATH`` via ``shutil.which``.
    """
    override = env_override if env_override is not None else os.environ.get("BLENDER_BIN")
    if override:
        candidate = Path(override).expanduser().resolve()
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
        return None

    base = apps_dir if apps_dir is not None else (Path.home() / "Downloads" / "Apps")
    if base.is_dir():
        matches = [
            p
            for p in base.glob("blender-*-linux-x64/blender")
            if p.is_file() and os.access(p, os.X_OK)
        ]
        if matches:
            matches.sort(key=_version_sort_key)
            return str(matches[-1].resolve())

    on_path = shutil.which("blender")
    if on_path:
        return str(Path(on_path).resolve())
    return None


def _tail(text: str | None, limit: int = MAX_OUTPUT_TAIL) -> str:
    if not text:
        return ""
    if len(text) <= limit:
        return text
    return "...[truncated]...\n" + text[-limit:]


def _resolve_path(raw: str) -> Path:
    return Path(raw).expanduser().resolve()


def _parse_version_output(stdout: str) -> dict[str, Any]:
    """Parse ``blender --version`` stdout into structured fields."""
    info: dict[str, Any] = {"version": None, "build": {}}
    for line in stdout.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        m = re.match(r"^Blender\s+([^\s(]+)", stripped)
        if m and info["version"] is None:
            info["version"] = m.group(1)
            continue
        for field in ("build date", "build time", "build hash", "build branch", "build platform", "build type"):
            prefix = f"{field}:"
            if stripped.startswith(prefix):
                key = field.replace("build ", "")
                info["build"][key] = stripped[len(prefix) :].strip()
                break
    return info


def _extract_sentinel_json(stdout: str, sentinel: str = JSON_SENTINEL) -> dict[str, Any] | None:
    """Extract the last JSON object emitted after ``sentinel`` in stdout."""
    found: dict[str, Any] | None = None
    for line in stdout.splitlines():
        if sentinel in line:
            payload = line.split(sentinel, 1)[1].strip()
            try:
                parsed = json.loads(payload)
                if isinstance(parsed, dict):
                    found = parsed
            except json.JSONDecodeError:
                continue
    return found


def _extract_script_json(stdout: str) -> Any | None:
    """Extract JSON from a user script's stdout.

    Checks ``__BLENDER_MCP_JSON__:`` or ``JSON_OUTPUT:`` prefixes first, then
    falls back to parsing the last non-empty line if it looks like JSON.
    """
    for prefix in (JSON_SENTINEL, "JSON_OUTPUT:"):
        for line in reversed(stdout.splitlines()):
            if prefix in line:
                payload = line.split(prefix, 1)[1].strip()
                try:
                    return json.loads(payload)
                except json.JSONDecodeError:
                    pass

    for line in reversed(stdout.splitlines()):
        stripped = line.strip()
        if not stripped or stripped == "Blender quit":
            continue
        if stripped.startswith(("{", "[")):
            try:
                return json.loads(stripped)
            except json.JSONDecodeError:
                return None
        break
    return None


def build_blender_command(
    blender_bin: str,
    script_path: str | Path,
    *,
    blend_path: str | Path | None = None,
    args: list[str] | None = None,
    factory_startup: bool = True,
) -> list[str]:
    """Build a safe argv list for headless Blender script execution."""
    cmd: list[str] = [str(blender_bin), "-b"]
    if factory_startup:
        cmd.append("--factory-startup")
    if blend_path is not None:
        cmd.append(str(blend_path))
    cmd.extend(["--python", str(script_path)])
    if args:
        cmd.append("--")
        cmd.extend(str(a) for a in args)
    return cmd


def _run_blender_inline(
    script_code: str,
    *,
    blend_path: Path | None = None,
    config: dict[str, Any] | None = None,
    factory_startup: bool = True,
    timeout: int = 120,
) -> dict[str, Any]:
    """Write an inline Python script and JSON config to a temp dir and run Blender headless."""
    blender_bin = find_blender_binary()
    if not blender_bin:
        return {
            "ok": False,
            "error": (
                "Blender binary not found. Install Blender under ~/Downloads/Apps/blender-*-linux-x64/blender "
                "or set BLENDER_BIN."
            ),
        }

    with tempfile.TemporaryDirectory(prefix="blender_mcp_") as tmpdir:
        tmp = Path(tmpdir)
        script_file = tmp / "task.py"
        script_file.write_text(script_code, encoding="utf-8")

        args: list[str] = []
        if config is not None:
            cfg_file = tmp / "config.json"
            cfg_file.write_text(json.dumps(config), encoding="utf-8")
            args.append(str(cfg_file))

        cmd = build_blender_command(
            blender_bin,
            script_file,
            blend_path=blend_path,
            args=args,
            factory_startup=factory_startup,
        )

        started = time.monotonic()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=max(1, int(timeout)),
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            return {
                "ok": False,
                "error": f"Blender timed out after {timeout}s",
                "timed_out": True,
                "stdout_tail": _tail(exc.stdout if isinstance(exc.stdout, str) else ""),
                "stderr_tail": _tail(exc.stderr if isinstance(exc.stderr, str) else ""),
            }
        except OSError as exc:
            return {"ok": False, "error": f"Failed to launch Blender: {exc}"}

        duration = round(time.monotonic() - started, 3)
        payload = _extract_sentinel_json(proc.stdout)
        if payload is not None:
            payload.setdefault("duration_sec", duration)
            if not payload.get("ok", False):
                payload.setdefault("returncode", proc.returncode)
                payload.setdefault("stderr_tail", _tail(proc.stderr))
            return payload

        return {
            "ok": False,
            "error": f"Blender exited with code {proc.returncode} without producing structured JSON output.",
            "returncode": proc.returncode,
            "duration_sec": duration,
            "stdout_tail": _tail(proc.stdout),
            "stderr_tail": _tail(proc.stderr),
        }


# ---------------------------------------------------------------------------
# Inline Blender Python scripts (executed inside Blender's bundled bpy)
# ---------------------------------------------------------------------------

_SCRIPT_PROBE_INFO = f"""\
import bpy, json, sys, traceback

SENTINEL = {JSON_SENTINEL!r}
try:
    engines = []
    for eng in ("BLENDER_EEVEE", "BLENDER_WORKBENCH", "CYCLES"):
        try:
            bpy.context.scene.render.engine = eng
            engines.append(eng)
        except Exception:
            pass

    cycles_devices = []
    cycles_available = "CYCLES" in engines
    if cycles_available:
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.refresh_devices()
            seen = set()
            for dev in prefs.devices:
                key = (dev.type, dev.name)
                if key in seen:
                    continue
                seen.add(key)
                cycles_devices.append({{"name": dev.name, "type": dev.type, "use": bool(dev.use)}})
        except Exception as exc:
            cycles_devices.append({{"error": str(exc)}})

    out = {{
        "ok": True,
        "blender_version": bpy.app.version_string,
        "version_tuple": list(bpy.app.version),
        "engines": engines,
        "cycles_available": cycles_available,
        "cycles_devices": cycles_devices,
    }}
    print(SENTINEL + json.dumps(out))
except Exception as exc:
    print(SENTINEL + json.dumps({{"ok": False, "error": str(exc), "traceback": traceback.format_exc()[-2000:]}}))
    sys.exit(1)
"""

_SCRIPT_INSPECT_BLEND = f"""\
import bpy, json, sys, traceback

SENTINEL = {JSON_SENTINEL!r}
MAX_OBJECTS = 200
MAX_BONES = 200

def _r(vec):
    return [round(float(x), 4) for x in vec]

try:
    scenes = []
    for sc in bpy.data.scenes:
        scenes.append({{
            "name": sc.name,
            "frame_start": sc.frame_start,
            "frame_end": sc.frame_end,
            "fps": sc.render.fps,
            "render_engine": sc.render.engine,
            "resolution": [sc.render.resolution_x, sc.render.resolution_y],
            "active_camera": sc.camera.name if sc.camera else None,
        }})

    total_verts = 0
    total_faces = 0
    mesh_count = 0
    objects = []
    all_objs = list(bpy.data.objects)
    objects_truncated = len(all_objs) > MAX_OBJECTS

    for idx, obj in enumerate(all_objs):
        mesh_stats = None
        if obj.type == "MESH" and obj.data is not None:
            mesh_count += 1
            me = obj.data
            v_cnt = len(me.vertices)
            p_cnt = len(me.polygons)
            total_verts += v_cnt
            total_faces += p_cnt
            if idx < MAX_OBJECTS:
                tri_cnt = sum(max(0, len(p.vertices) - 2) for p in me.polygons)
                mesh_stats = {{
                    "vertices": v_cnt,
                    "edges": len(me.edges),
                    "polygons": p_cnt,
                    "triangles": tri_cnt,
                    "uv_layers": [uv.name for uv in me.uv_layers],
                    "vertex_groups": len(obj.vertex_groups),
                    "shape_keys": len(me.shape_keys.key_blocks) if me.shape_keys else 0,
                }}

        if idx < MAX_OBJECTS:
            entry = {{
                "name": obj.name,
                "type": obj.type,
                "location": _r(obj.location),
                "rotation_euler": _r(obj.rotation_euler),
                "scale": _r(obj.scale),
                "dimensions": _r(obj.dimensions),
                "visible": not obj.hide_viewport,
                "parent": obj.parent.name if obj.parent else None,
                "collections": [c.name for c in obj.users_collection],
                "modifiers": [{{"name": m.name, "type": m.type}} for m in obj.modifiers],
            }}
            if mesh_stats is not None:
                entry["mesh"] = mesh_stats
            if obj.type == "ARMATURE" and obj.data is not None:
                entry["armature_bone_count"] = len(obj.data.bones)
            objects.append(entry)

    armatures = []
    for arm in bpy.data.armatures:
        bones_list = list(arm.bones)
        armatures.append({{
            "name": arm.name,
            "bone_count": len(bones_list),
            "bones_truncated": len(bones_list) > MAX_BONES,
            "bones": [
                {{
                    "name": b.name,
                    "parent": b.parent.name if b.parent else None,
                    "head": _r(b.head_local),
                    "tail": _r(b.tail_local),
                }}
                for b in bones_list[:MAX_BONES]
            ],
        }})

    materials = [
        {{"name": m.name, "use_nodes": bool(m.use_nodes), "users": m.users}}
        for m in bpy.data.materials
    ]

    actions = []
    for act in bpy.data.actions:
        act_info = {{
            "name": act.name,
            "frame_range": [round(float(act.frame_range[0]), 2), round(float(act.frame_range[1]), 2)],
            "users": act.users,
        }}
        if hasattr(act, "fcurves"):
            act_info["fcurve_count"] = len(act.fcurves)
        if hasattr(act, "slots"):
            act_info["slot_count"] = len(act.slots)
        actions.append(act_info)

    cameras = [
        {{
            "name": cam.name,
            "type": cam.type,
            "lens": round(float(cam.lens), 2),
            "ortho_scale": round(float(cam.ortho_scale), 3),
            "clip_start": round(float(cam.clip_start), 4),
            "clip_end": round(float(cam.clip_end), 2),
        }}
        for cam in bpy.data.cameras
    ]

    collections = [
        {{
            "name": col.name,
            "object_count": len(col.objects),
            "objects": [o.name for o in list(col.objects)[:50]],
        }}
        for col in bpy.data.collections
    ]

    out = {{
        "ok": True,
        "blender_version": bpy.app.version_string,
        "scenes": scenes,
        "objects": objects,
        "objects_truncated": objects_truncated,
        "armatures": armatures,
        "materials": materials,
        "actions": actions,
        "cameras": cameras,
        "collections": collections,
        "summary": {{
            "scene_count": len(scenes),
            "object_count": len(all_objs),
            "mesh_count": mesh_count,
            "total_vertices": total_verts,
            "total_faces": total_faces,
            "armature_count": len(armatures),
            "material_count": len(materials),
            "action_count": len(actions),
            "camera_count": len(cameras),
            "collection_count": len(collections),
        }},
    }}
    print(SENTINEL + json.dumps(out))
except Exception as exc:
    print(SENTINEL + json.dumps({{"ok": False, "error": str(exc), "traceback": traceback.format_exc()[-2000:]}}))
    sys.exit(1)
"""

_SCRIPT_EXPORT_GLB = f"""\
import bpy, json, os, sys, traceback

SENTINEL = {JSON_SENTINEL!r}
try:
    argv = sys.argv[sys.argv.index("--") + 1:]
    with open(argv[0], "r", encoding="utf-8") as fh:
        cfg = json.load(fh)

    in_path = cfg["input_path"]
    out_path = cfg["output_path"]
    ext = os.path.splitext(in_path)[1].lower()

    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=in_path)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=in_path)
        elif ext == ".obj":
            bpy.ops.wm.obj_import(filepath=in_path)
        elif ext in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=in_path)
        else:
            raise ValueError(f"Unsupported input extension: {{ext}}")

    selected = cfg.get("selected_objects")
    use_selection = False
    exported_names = [o.name for o in bpy.data.objects]
    if selected:
        use_selection = True
        bpy.ops.object.select_all(action="DESELECT")
        missing = []
        found = []
        for name in selected:
            obj = bpy.data.objects.get(name)
            if obj is None:
                missing.append(name)
            else:
                obj.select_set(True)
                found.append(name)
        if missing:
            raise ValueError(f"Selected objects not found in scene: {{missing}}")
        if found:
            bpy.context.view_layer.objects.active = bpy.data.objects[found[0]]
        exported_names = found

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    kwargs = {{
        "filepath": out_path,
        "export_format": cfg["export_format"],
        "export_apply": bool(cfg["apply_modifiers"]),
        "export_yup": bool(cfg["y_up"]),
        "export_animations": bool(cfg["export_animations"]),
        "export_draco_mesh_compression_enable": bool(cfg["draco_compression"]),
        "export_image_format": cfg["image_format"],
        "export_materials": cfg["export_materials"],
        "use_selection": use_selection,
    }}
    bpy.ops.export_scene.gltf(**kwargs)

    if not os.path.isfile(out_path) or os.path.getsize(out_path) == 0:
        raise RuntimeError(f"Export completed but output file is missing or empty: {{out_path}}")

    out = {{
        "ok": True,
        "input_path": in_path,
        "output_path": out_path,
        "format": cfg["export_format"],
        "size_bytes": os.path.getsize(out_path),
        "exported_objects": exported_names[:200],
        "exported_object_count": len(exported_names),
    }}
    print(SENTINEL + json.dumps(out))
except Exception as exc:
    print(SENTINEL + json.dumps({{"ok": False, "error": str(exc), "traceback": traceback.format_exc()[-2000:]}}))
    sys.exit(1)
"""

_SCRIPT_RENDER_PREVIEW = f"""\
import bpy, json, math, os, sys, traceback
from mathutils import Vector

SENTINEL = {JSON_SENTINEL!r}

def _compute_bounds():
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mins = Vector((float("inf"), float("inf"), float("inf")))
    maxs = Vector((float("-inf"), float("-inf"), float("-inf")))
    found = False
    for obj in bpy.context.scene.objects:
        if obj.type not in ("MESH", "CURVE", "SURFACE", "META", "FONT"):
            continue
        if obj.hide_render:
            continue
        eval_obj = obj.evaluated_get(depsgraph)
        for corner in eval_obj.bound_box:
            wc = eval_obj.matrix_world @ Vector(corner)
            mins.x = min(mins.x, wc.x)
            mins.y = min(mins.y, wc.y)
            mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x)
            maxs.y = max(maxs.y, wc.y)
            maxs.z = max(maxs.z, wc.z)
            found = True
    if not found:
        return Vector((0.0, 0.0, 0.0)), 1.5
    center = (mins + maxs) * 0.5
    radius = max((maxs - mins).length * 0.5, 0.1)
    return center, radius

def _point_at(obj, target):
    direction = target - obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    obj.rotation_euler = rot_quat.to_euler()

def _ensure_lighting(center, radius):
    has_light = any(o.type == "LIGHT" and not o.hide_render for o in bpy.context.scene.objects)
    if has_light:
        return
    dist = max(radius * 3.0, 3.0)
    specs = [
        ("PreviewKeyLight", (dist * 0.8, -dist * 0.9, dist * 1.1), 150.0 * (dist / 4.0) ** 2, radius * 1.2),
        ("PreviewFillLight", (-dist * 1.0, -dist * 0.5, dist * 0.5), 60.0 * (dist / 4.0) ** 2, radius * 1.6),
        ("PreviewRimLight", (0.0, dist * 1.1, dist * 0.9), 90.0 * (dist / 4.0) ** 2, radius * 1.2),
    ]
    for name, offset, energy, size in specs:
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = max(size, 1.0)
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        bpy.context.scene.collection.objects.link(lobj)
        lobj.location = center + Vector(offset)
        _point_at(lobj, center)

try:
    argv = sys.argv[sys.argv.index("--") + 1:]
    with open(argv[0], "r", encoding="utf-8") as fh:
        cfg = json.load(fh)

    in_path = cfg["input_path"]
    out_dir = cfg["output_dir"]
    ext = os.path.splitext(in_path)[1].lower()

    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=in_path)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if ext in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=in_path)
        elif ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=in_path)
        elif ext == ".obj":
            bpy.ops.wm.obj_import(filepath=in_path)
        else:
            raise ValueError(f"Unsupported input extension: {{ext}}")

    scene = bpy.context.scene
    engine = cfg["engine"]
    scene.render.engine = engine
    if engine == "CYCLES":
        scene.cycles.device = cfg["cycles_device"]
        scene.cycles.samples = int(cfg["samples"])
    elif engine == "BLENDER_EEVEE" and hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = int(cfg["samples"])

    scene.render.resolution_x = int(cfg["width"])
    scene.render.resolution_y = int(cfg["height"])
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = bool(cfg["transparent"])
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if cfg["transparent"] else "RGB"

    center, radius = _compute_bounds()
    _ensure_lighting(center, radius)

    angles = int(cfg["angles"])
    use_existing = bool(cfg["use_existing_camera"]) and angles == 1 and scene.camera is not None

    cam_obj = scene.camera if use_existing else None
    if cam_obj is None:
        cam_data = bpy.data.cameras.new(name="PreviewCamera")
        cam_data.type = cfg["camera_type"]
        if cam_data.type == "ORTHO":
            cam_data.ortho_scale = max(radius * 2.4, 0.5)
        else:
            cam_data.lens = 50.0
        cam_data.clip_start = max(radius * 0.01, 0.01)
        cam_data.clip_end = max(radius * 50.0, 100.0)
        cam_obj = bpy.data.objects.new(name="PreviewCamera", object_data=cam_data)
        scene.collection.objects.link(cam_obj)
        scene.camera = cam_obj

    os.makedirs(out_dir, exist_ok=True)
    renders = []
    elev_rad = math.radians(float(cfg["elevation_deg"]))
    base_az = float(cfg["azimuth_deg"])
    dist = max(radius * float(cfg["distance_scale"]), 1.0)
    prefix = cfg["filename_prefix"]

    for i in range(angles):
        az_deg = (base_az + (360.0 * i / angles)) % 360.0
        if not use_existing:
            az_rad = math.radians(az_deg)
            horiz = dist * math.cos(elev_rad)
            cam_obj.location = Vector((
                center.x + horiz * math.sin(az_rad),
                center.y - horiz * math.cos(az_rad),
                center.z + dist * math.sin(elev_rad),
            ))
            _point_at(cam_obj, center)

        if angles == 1:
            fname = f"{{prefix}}.png"
        else:
            fname = f"{{prefix}}_{{i:02d}}_{{int(round(az_deg)):03d}}deg.png"
        out_file = os.path.join(out_dir, fname)
        scene.render.filepath = out_file
        bpy.ops.render.render(write_still=True)

        if not os.path.isfile(out_file) or os.path.getsize(out_file) == 0:
            raise RuntimeError(f"Render failed to produce non-empty PNG: {{out_file}}")
        renders.append({{
            "angle_deg": round(az_deg, 2),
            "path": out_file,
            "size_bytes": os.path.getsize(out_file),
        }})

    out = {{
        "ok": True,
        "input_path": in_path,
        "output_dir": out_dir,
        "engine": engine,
        "camera_type": cam_obj.data.type,
        "resolution": [int(cfg["width"]), int(cfg["height"])],
        "transparent": bool(cfg["transparent"]),
        "renders": renders,
    }}
    print(SENTINEL + json.dumps(out))
except Exception as exc:
    print(SENTINEL + json.dumps({{"ok": False, "error": str(exc), "traceback": traceback.format_exc()[-2000:]}}))
    sys.exit(1)
"""

_SCRIPT_CREATE_PRIMITIVE_SCENE = f"""\
import bpy, json, math, os, sys, traceback
from mathutils import Vector

SENTINEL = {JSON_SENTINEL!r}

def _point_at(obj, target):
    direction = target - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

try:
    argv = sys.argv[sys.argv.index("--") + 1:]
    with open(argv[0], "r", encoding="utf-8") as fh:
        cfg = json.load(fh)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = cfg["engine"]

    size = float(cfg["size"])
    half = size * 0.5
    prim = cfg["primitive"]

    if prim == "cube":
        bpy.ops.mesh.primitive_cube_add(size=size, location=(0.0, 0.0, half))
    elif prim == "uv_sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=half, location=(0.0, 0.0, half))
    elif prim == "ico_sphere":
        bpy.ops.mesh.primitive_ico_sphere_add(radius=half, location=(0.0, 0.0, half))
    elif prim == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(radius=half * 0.6, depth=size, location=(0.0, 0.0, half))
    elif prim == "cone":
        bpy.ops.mesh.primitive_cone_add(radius1=half * 0.7, depth=size, location=(0.0, 0.0, half))
    elif prim == "torus":
        bpy.ops.mesh.primitive_torus_add(major_radius=half, minor_radius=half * 0.25, location=(0.0, 0.0, half * 0.25))
    elif prim == "monkey":
        bpy.ops.mesh.primitive_monkey_add(size=size, location=(0.0, 0.0, half))
    elif prim == "plane":
        bpy.ops.mesh.primitive_plane_add(size=size, location=(0.0, 0.0, 0.0))
    elif prim == "none":
        pass
    else:
        raise ValueError(f"Unknown primitive: {{prim}}")

    target = Vector((0.0, 0.0, half if prim not in ("none", "plane") else 0.0))

    if cfg.get("add_ground"):
        bpy.ops.mesh.primitive_plane_add(size=max(size * 6.0, 10.0), location=(0.0, 0.0, 0.0))
        bpy.context.active_object.name = "Ground"

    # Camera
    cam_data = bpy.data.cameras.new(name="Camera")
    cam_data.type = cfg["camera_type"]
    if cam_data.type == "ORTHO":
        cam_data.ortho_scale = max(size * 2.2, 2.0)
    else:
        cam_data.lens = 50.0
    cam_obj = bpy.data.objects.new(name="Camera", object_data=cam_data)
    scene.collection.objects.link(cam_obj)
    dist = max(size * 3.0, 4.0)
    cam_obj.location = target + Vector((dist * 0.65, -dist * 0.85, dist * 0.55))
    _point_at(cam_obj, target)
    scene.camera = cam_obj

    # 3-point lighting
    if cfg.get("three_point_lighting", True):
        light_specs = [
            ("KeyLight", (dist * 0.8, -dist * 0.9, dist * 1.1), 200.0, size * 1.2),
            ("FillLight", (-dist * 1.0, -dist * 0.5, dist * 0.5), 80.0, size * 1.8),
            ("RimLight", (0.0, dist * 1.1, dist * 0.9), 120.0, size * 1.2),
        ]
        for lname, offset, energy, lsize in light_specs:
            ldata = bpy.data.lights.new(name=lname, type="AREA")
            ldata.energy = energy
            ldata.size = max(lsize, 1.0)
            lobj = bpy.data.objects.new(name=lname, object_data=ldata)
            scene.collection.objects.link(lobj)
            lobj.location = target + Vector(offset)
            _point_at(lobj, target)

    # Optional reference image empty
    ref_img = cfg.get("reference_image")
    if ref_img:
        img = bpy.data.images.load(ref_img)
        empty = bpy.data.objects.new(name="ReferenceImage", object_data=None)
        empty.empty_display_type = "IMAGE"
        empty.empty_display_size = max(size * 1.5, 2.0)
        empty.data = img
        empty.location = (0.0, size, half)
        empty.rotation_euler = (math.radians(90.0), 0.0, 0.0)
        scene.collection.objects.link(empty)

    out_path = cfg["output_path"]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=out_path)

    if not os.path.isfile(out_path) or os.path.getsize(out_path) == 0:
        raise RuntimeError(f"Failed to save .blend file: {{out_path}}")

    out = {{
        "ok": True,
        "output_path": out_path,
        "size_bytes": os.path.getsize(out_path),
        "primitive": prim,
        "engine": cfg["engine"],
        "objects": [o.name for o in bpy.data.objects],
    }}
    print(SENTINEL + json.dumps(out))
except Exception as exc:
    print(SENTINEL + json.dumps({{"ok": False, "error": str(exc), "traceback": traceback.format_exc()[-2000:]}}))
    sys.exit(1)
"""


# ---------------------------------------------------------------------------
# Core implementation shared by health & blender_info
# ---------------------------------------------------------------------------


def _collect_blender_info(probe_engines: bool = False, timeout: int = 30) -> dict[str, Any]:
    blender_bin = find_blender_binary()
    base: dict[str, Any] = {
        "ok": False,
        "server": SERVER_NAME,
        "binary": blender_bin,
        "version": None,
        "capabilities": list(CAPABILITIES),
        "tools": list(TOOL_NAMES),
    }
    if not blender_bin:
        base["error"] = (
            "Blender binary not found. Install Blender under ~/Downloads/Apps/blender-*-linux-x64/blender "
            "or set BLENDER_BIN."
        )
        return base

    try:
        proc = subprocess.run(
            [blender_bin, "--version"],
            capture_output=True,
            text=True,
            timeout=max(1, int(timeout)),
            check=False,
        )
    except subprocess.TimeoutExpired:
        base["error"] = f"blender --version timed out after {timeout}s"
        return base
    except OSError as exc:
        base["error"] = f"Failed to execute Blender: {exc}"
        return base

    if proc.returncode != 0:
        base["error"] = f"blender --version exited with code {proc.returncode}"
        base["stderr_tail"] = _tail(proc.stderr)
        return base

    parsed = _parse_version_output(proc.stdout)
    base["ok"] = True
    base["version"] = parsed["version"]
    base["build"] = parsed["build"]

    if probe_engines:
        probe = _run_blender_inline(_SCRIPT_PROBE_INFO, timeout=timeout)
        if probe.get("ok"):
            base["engines"] = probe.get("engines", [])
            base["cycles_available"] = probe.get("cycles_available", False)
            base["cycles_devices"] = probe.get("cycles_devices", [])
        else:
            base["probe_warning"] = probe.get("error", "Engine probe failed")

    return base


# ---------------------------------------------------------------------------
# MCP Tools
# ---------------------------------------------------------------------------


@mcp.tool()
def health(probe_engines: bool = False) -> dict[str, Any]:
    """Check Blender MCP server health, located Blender binary, version, and tools.

    Args:
        probe_engines: If True, also launch Blender headless to probe EEVEE/Cycles/GPU devices.
    """
    return _collect_blender_info(probe_engines=probe_engines)


@mcp.tool()
def blender_info(probe_engines: bool = True) -> dict[str, Any]:
    """Locate Blender binary, report version, build metadata, and GPU/EEVEE/Cycles info.

    Args:
        probe_engines: Probe render engines and Cycles GPU/CPU devices via headless Blender (default True).
    """
    return _collect_blender_info(probe_engines=probe_engines)


@mcp.tool()
def inspect_blend(blend_path: str, timeout: int = 60) -> dict[str, Any]:
    """Inspect a .blend file headless and return objects, meshes, armatures, materials, actions, cameras, and collections.

    Args:
        blend_path: Path to an existing ``.blend`` file.
        timeout: Maximum execution time in seconds (default 60).
    """
    resolved = _resolve_path(blend_path)
    if not resolved.is_file():
        return {"ok": False, "error": f"Blend file not found: {resolved}"}
    if resolved.suffix.lower() != ".blend":
        return {"ok": False, "error": f"Expected a .blend file, got: {resolved.name}"}

    res = _run_blender_inline(_SCRIPT_INSPECT_BLEND, blend_path=resolved, timeout=timeout)
    if res.get("ok"):
        res["path"] = str(resolved)
    return res


@mcp.tool()
def export_glb(
    input_path: str,
    output_path: str,
    export_format: str = "GLB",
    apply_modifiers: bool = True,
    y_up: bool = True,
    export_animations: bool = True,
    draco_compression: bool = False,
    image_format: str = "AUTO",
    export_materials: str = "EXPORT",
    selected_objects: list[str] | None = None,
    timeout: int = 120,
) -> dict[str, Any]:
    """Export a .blend (or convert .fbx/.obj/.glb/.gltf) to Godot-friendly .glb/.gltf headless.

    Args:
        input_path: Source ``.blend``, ``.fbx``, ``.obj``, ``.glb``, or ``.gltf`` file.
        output_path: Destination ``.glb`` or ``.gltf`` path (parent directories created automatically).
        export_format: ``GLB``, ``GLTF_SEPARATE``, or ``GLTF_EMBEDDED`` (default ``GLB``).
        apply_modifiers: Apply object modifiers on export (default True).
        y_up: Convert Blender Z-up to glTF/Godot Y-up (default True).
        export_animations: Include actions/armature animations (default True).
        draco_compression: Enable Draco mesh compression (default False).
        image_format: Texture export format: ``AUTO``, ``JPEG``, ``WEBP``, or ``NONE``.
        export_materials: Material export mode: ``EXPORT``, ``PLACEHOLDER``, or ``NONE``.
        selected_objects: Optional list of object names to export exclusively.
        timeout: Maximum execution time in seconds (default 120).
    """
    in_resolved = _resolve_path(input_path)
    if not in_resolved.is_file():
        return {"ok": False, "error": f"Input file not found: {in_resolved}"}
    if in_resolved.suffix.lower() not in SUPPORTED_IMPORT_EXTS:
        return {
            "ok": False,
            "error": f"Unsupported input extension '{in_resolved.suffix}'. Supported: {list(SUPPORTED_IMPORT_EXTS)}",
        }

    fmt = export_format.upper()
    if fmt not in VALID_EXPORT_FORMATS:
        return {"ok": False, "error": f"Invalid export_format '{export_format}'. Choose from {list(VALID_EXPORT_FORMATS)}"}

    img_fmt = image_format.upper()
    if img_fmt not in VALID_IMAGE_FORMATS:
        return {"ok": False, "error": f"Invalid image_format '{image_format}'. Choose from {list(VALID_IMAGE_FORMATS)}"}

    mat_mode = export_materials.upper()
    if mat_mode not in VALID_EXPORT_MATERIALS:
        return {
            "ok": False,
            "error": f"Invalid export_materials '{export_materials}'. Choose from {list(VALID_EXPORT_MATERIALS)}",
        }

    out_resolved = _resolve_path(output_path)
    out_resolved.parent.mkdir(parents=True, exist_ok=True)

    cfg = {
        "input_path": str(in_resolved),
        "output_path": str(out_resolved),
        "export_format": fmt,
        "apply_modifiers": bool(apply_modifiers),
        "y_up": bool(y_up),
        "export_animations": bool(export_animations),
        "draco_compression": bool(draco_compression),
        "image_format": img_fmt,
        "export_materials": mat_mode,
        "selected_objects": list(selected_objects) if selected_objects else None,
    }
    return _run_blender_inline(_SCRIPT_EXPORT_GLB, config=cfg, timeout=timeout)


@mcp.tool()
def render_preview(
    input_path: str,
    output_dir: str,
    angles: int = 1,
    width: int = 512,
    height: int = 512,
    camera_type: str = "PERSP",
    transparent: bool = False,
    engine: str = "BLENDER_EEVEE",
    samples: int = 32,
    cycles_device: str = "CPU",
    elevation_deg: float = 20.0,
    azimuth_deg: float = 35.0,
    distance_scale: float = 2.4,
    use_existing_camera: bool = False,
    filename_prefix: str = "preview",
    timeout: int = 180,
) -> dict[str, Any]:
    """Headless render a single preview or N-angle turntable PNGs of a .blend/.glb/.fbx/.obj model.

    Args:
        input_path: Path to ``.blend``, ``.glb``, ``.gltf``, ``.fbx``, or ``.obj``.
        output_dir: Directory where rendered PNG(s) will be saved.
        angles: Number of turntable angles (1..36; default 1).
        width: Output width in pixels (16..4096; default 512).
        height: Output height in pixels (16..4096; default 512).
        camera_type: ``PERSP`` or ``ORTHO`` (default ``PERSP``).
        transparent: Render with transparent RGBA background (default False).
        engine: ``BLENDER_EEVEE``, ``CYCLES``, or ``BLENDER_WORKBENCH`` (default ``BLENDER_EEVEE``).
        samples: Render samples (default 32).
        cycles_device: ``CPU`` (default, avoids GPU contention) or ``GPU`` when engine is ``CYCLES``.
        elevation_deg: Camera elevation in degrees (default 20.0).
        azimuth_deg: Starting azimuth in degrees (default 35.0).
        distance_scale: Camera distance multiplier relative to model bounding radius (default 2.4).
        use_existing_camera: If True and ``angles == 1``, reuse scene's active camera if present.
        filename_prefix: Output PNG filename prefix (default ``preview``).
        timeout: Maximum execution time in seconds (default 180).
    """
    in_resolved = _resolve_path(input_path)
    if not in_resolved.is_file():
        return {"ok": False, "error": f"Input file not found: {in_resolved}"}
    if in_resolved.suffix.lower() not in SUPPORTED_IMPORT_EXTS:
        return {
            "ok": False,
            "error": f"Unsupported input extension '{in_resolved.suffix}'. Supported: {list(SUPPORTED_IMPORT_EXTS)}",
        }

    if not (1 <= angles <= 36):
        return {"ok": False, "error": "angles must be between 1 and 36"}
    if not (16 <= width <= 4096 and 16 <= height <= 4096):
        return {"ok": False, "error": "width and height must be between 16 and 4096"}
    if samples < 1 or samples > 4096:
        return {"ok": False, "error": "samples must be between 1 and 4096"}

    cam_type = camera_type.upper()
    if cam_type not in VALID_CAMERA_TYPES:
        return {"ok": False, "error": f"Invalid camera_type '{camera_type}'. Choose from {list(VALID_CAMERA_TYPES)}"}

    eng = engine.upper()
    if eng not in VALID_ENGINES:
        return {"ok": False, "error": f"Invalid engine '{engine}'. Choose from {list(VALID_ENGINES)}"}

    cdev = cycles_device.upper()
    if cdev not in VALID_CYCLES_DEVICES:
        return {"ok": False, "error": f"Invalid cycles_device '{cycles_device}'. Choose from {list(VALID_CYCLES_DEVICES)}"}

    safe_prefix = re.sub(r"[^A-Za-z0-9._-]+", "_", filename_prefix).strip("._") or "preview"
    out_resolved = _resolve_path(output_dir)
    out_resolved.mkdir(parents=True, exist_ok=True)

    cfg = {
        "input_path": str(in_resolved),
        "output_dir": str(out_resolved),
        "angles": int(angles),
        "width": int(width),
        "height": int(height),
        "camera_type": cam_type,
        "transparent": bool(transparent),
        "engine": eng,
        "samples": int(samples),
        "cycles_device": cdev,
        "elevation_deg": float(elevation_deg),
        "azimuth_deg": float(azimuth_deg),
        "distance_scale": float(distance_scale),
        "use_existing_camera": bool(use_existing_camera),
        "filename_prefix": safe_prefix,
    }
    return _run_blender_inline(_SCRIPT_RENDER_PREVIEW, config=cfg, timeout=timeout)


@mcp.tool()
def run_blender_script(
    script: str | None = None,
    script_path: str | None = None,
    blend_path: str | None = None,
    args: list[str] | None = None,
    factory_startup: bool = True,
    timeout: int = 120,
) -> dict[str, Any]:
    """Execute a Blender Python script headless against an optional .blend file with JSON capture and timeout.

    Provide exactly one of ``script`` (inline Python source) or ``script_path`` (path to a ``.py`` file).
    To return structured JSON, print ``JSON_OUTPUT:<json>`` or emit a JSON object on the final stdout line.

    Args:
        script: Inline Python source code to execute inside Blender.
        script_path: Path to an existing Python script file.
        blend_path: Optional ``.blend`` file to open before running the script.
        args: Optional CLI arguments passed to the script after ``--``.
        factory_startup: Pass ``--factory-startup`` to ignore user addons/prefs (default True).
        timeout: Maximum execution time in seconds (default 120).
    """
    if bool(script) == bool(script_path):
        return {"ok": False, "error": "Provide exactly one of 'script' or 'script_path'."}

    blender_bin = find_blender_binary()
    if not blender_bin:
        return {
            "ok": False,
            "error": (
                "Blender binary not found. Install Blender under ~/Downloads/Apps/blender-*-linux-x64/blender "
                "or set BLENDER_BIN."
            ),
        }

    resolved_blend: Path | None = None
    if blend_path:
        resolved_blend = _resolve_path(blend_path)
        if not resolved_blend.is_file():
            return {"ok": False, "error": f"Blend file not found: {resolved_blend}"}

    with tempfile.TemporaryDirectory(prefix="blender_mcp_script_") as tmpdir:
        if script_path:
            resolved_script = _resolve_path(script_path)
            if not resolved_script.is_file():
                return {"ok": False, "error": f"Script file not found: {resolved_script}"}
        else:
            resolved_script = Path(tmpdir) / "inline_script.py"
            resolved_script.write_text(script or "", encoding="utf-8")

        cmd = build_blender_command(
            blender_bin,
            resolved_script,
            blend_path=resolved_blend,
            args=args,
            factory_startup=factory_startup,
        )

        started = time.monotonic()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=max(1, int(timeout)),
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            return {
                "ok": False,
                "error": f"Blender script timed out after {timeout}s",
                "timed_out": True,
                "stdout_tail": _tail(exc.stdout if isinstance(exc.stdout, str) else ""),
                "stderr_tail": _tail(exc.stderr if isinstance(exc.stderr, str) else ""),
            }
        except OSError as exc:
            return {"ok": False, "error": f"Failed to launch Blender: {exc}"}

        duration = round(time.monotonic() - started, 3)
        has_traceback = "Traceback (most recent call last):" in (proc.stderr + "\n" + proc.stdout)
        parsed_json = _extract_script_json(proc.stdout)
        ok = proc.returncode == 0 and not has_traceback

        result: dict[str, Any] = {
            "ok": ok,
            "returncode": proc.returncode,
            "has_traceback": has_traceback,
            "duration_sec": duration,
            "json_output": parsed_json,
            "stdout_tail": _tail(proc.stdout),
            "stderr_tail": _tail(proc.stderr),
        }
        if not ok:
            if has_traceback:
                result["error"] = "Blender script raised a Python traceback (check stderr_tail/stdout_tail)."
            else:
                result["error"] = f"Blender script exited with code {proc.returncode}."
        return result


@mcp.tool()
def create_primitive_scene(
    output_path: str,
    primitive: str = "cube",
    size: float = 2.0,
    add_ground: bool = False,
    three_point_lighting: bool = True,
    camera_type: str = "PERSP",
    reference_image: str | None = None,
    engine: str = "BLENDER_EEVEE",
    timeout: int = 60,
) -> dict[str, Any]:
    """Create a starter .blend scene with camera, 3-point lighting, optional primitive mesh, and optional reference image.

    Args:
        output_path: Destination ``.blend`` file path.
        primitive: Mesh to spawn: ``cube``, ``uv_sphere``, ``ico_sphere``, ``cylinder``, ``cone``, ``torus``, ``monkey``, ``plane``, or ``none``.
        size: Primitive scale in Blender units (default 2.0).
        add_ground: Add a ground plane at Z=0 (default False).
        three_point_lighting: Add Key, Fill, and Rim area lights aimed at the subject (default True).
        camera_type: ``PERSP`` or ``ORTHO`` (default ``PERSP``).
        reference_image: Optional path to an image file to add as a backdrop Reference Image Empty.
        engine: ``BLENDER_EEVEE``, ``CYCLES``, or ``BLENDER_WORKBENCH`` (default ``BLENDER_EEVEE``).
        timeout: Maximum execution time in seconds (default 60).
    """
    prim = primitive.lower()
    if prim not in VALID_PRIMITIVES:
        return {"ok": False, "error": f"Invalid primitive '{primitive}'. Choose from {list(VALID_PRIMITIVES)}"}
    if size <= 0:
        return {"ok": False, "error": "size must be positive"}

    cam_type = camera_type.upper()
    if cam_type not in VALID_CAMERA_TYPES:
        return {"ok": False, "error": f"Invalid camera_type '{camera_type}'. Choose from {list(VALID_CAMERA_TYPES)}"}

    eng = engine.upper()
    if eng not in VALID_ENGINES:
        return {"ok": False, "error": f"Invalid engine '{engine}'. Choose from {list(VALID_ENGINES)}"}

    ref_resolved: str | None = None
    if reference_image:
        ref_path = _resolve_path(reference_image)
        if not ref_path.is_file():
            return {"ok": False, "error": f"Reference image not found: {ref_path}"}
        ref_resolved = str(ref_path)

    out_resolved = _resolve_path(output_path)
    if out_resolved.suffix.lower() != ".blend":
        return {"ok": False, "error": f"output_path must end with .blend, got: {out_resolved.name}"}
    out_resolved.parent.mkdir(parents=True, exist_ok=True)

    cfg = {
        "output_path": str(out_resolved),
        "primitive": prim,
        "size": float(size),
        "add_ground": bool(add_ground),
        "three_point_lighting": bool(three_point_lighting),
        "camera_type": cam_type,
        "reference_image": ref_resolved,
        "engine": eng,
    }
    return _run_blender_inline(_SCRIPT_CREATE_PRIMITIVE_SCENE, config=cfg, timeout=timeout)


if __name__ == "__main__":
    mcp.run(transport="stdio")

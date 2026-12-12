"""Headless Blender bpy script: probe available render engines and Cycles devices."""

import json
import os
import sys
import traceback

import bpy

SENTINEL = os.environ.get("BLENDER_MCP_SENTINEL", "__BLENDER_MCP_JSON__:")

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
                cycles_devices.append(
                    {"name": dev.name, "type": dev.type, "use": bool(dev.use)}
                )
        except Exception as exc:
            cycles_devices.append({"error": str(exc)})

    out = {
        "ok": True,
        "blender_version": bpy.app.version_string,
        "version_tuple": list(bpy.app.version),
        "engines": engines,
        "cycles_available": cycles_available,
        "cycles_devices": cycles_devices,
    }
    print(SENTINEL + json.dumps(out))
except Exception as exc:
    print(
        SENTINEL
        + json.dumps(
            {
                "ok": False,
                "error": str(exc),
                "traceback": traceback.format_exc()[-2000:],
            }
        )
    )
    sys.exit(1)

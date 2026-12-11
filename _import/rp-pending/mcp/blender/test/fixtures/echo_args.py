"""Blender test script: echoes Blender's version and the args after `--` as JSON."""

import json
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
print("JSON_OUTPUT:" + json.dumps({"ver": list(bpy.app.version), "args": args}))

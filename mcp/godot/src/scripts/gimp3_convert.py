"""Headless GIMP 3.x batch conversion script executed via python-fu-eval."""

import os

import gi

gi.require_version("Gimp", "3.0")
from gi.repository import Gimp, Gio

src = os.environ["GIMP_MCP_INPUT"]
dst = os.environ["GIMP_MCP_OUTPUT"]
target_w = int(os.environ.get("GIMP_MCP_WIDTH", "0"))
target_h = int(os.environ.get("GIMP_MCP_HEIGHT", "0"))
should_flatten = os.environ.get("GIMP_MCP_FLATTEN", "0") == "1"

img = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(src))
assert img is not None, f"Failed to load {src}"

tw = target_w if target_w > 0 else img.get_width()
th = target_h if target_h > 0 else img.get_height()
if tw != img.get_width() or th != img.get_height():
    img.scale(tw, th)
if should_flatten:
    img.flatten()

ok = Gimp.file_save(Gimp.RunMode.NONINTERACTIVE, img, Gio.File.new_for_path(dst))
img.delete()
assert ok, f"Failed to save {dst}"

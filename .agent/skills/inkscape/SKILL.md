---
name: inkscape
description: Inkscape 1.4 CLI for SVG sources, icons and PNG exports
---
# Inkscape (1.4.3 verified, system package)

```bash
inkscape in.svg --export-type=png --export-filename=out.png -w 256        # by width
inkscape in.svg --export-type=png --export-filename=out.png -w 64 -h 64 --export-background-opacity=0
inkscape in.svg --export-type=svg --export-plain-svg --export-filename=clean.svg   # strip Inkscape metadata
inkscape in.svg --query-all                                                # object ids and boxes
```
- `.svg` is the source (commit it); game gets the PNG. Hand-written SVG (rect/path/text) needs no GUI.
- Convert text to paths before export if a font may be missing: `--export-text-to-path`.
- Check the PNG's real size with `file out.png` after export.

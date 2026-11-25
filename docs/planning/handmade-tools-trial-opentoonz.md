# Handmade animation tools trial: OpenToonz (plus Krita and Blender Grease Pencil)

Date: 2026-11-24. Agent: Claude. Goal: can an agent drive a "good old fashioned" 2D tool without a human at
the GUI, using the measured_cut smear frames over `measured_cut-locked.jpg`?

## Verdict

- OpenToonz: the renderer (`tcomposer`) works headless, but I could NOT get a scene with a level (image
  sequence) to load. Writing `.tnz` by hand is blocked by an under-documented, version-specific XML schema
  (no sample scene exists on this machine, no source). Empty scenes load and render; any scene containing a
  `<level>` fails with `expected begin tag`. No usable render was produced.
- OpenToonz cannot be steered via GUI automation: no xdotool/ydotool/wtype/dotool, `/dev/uinput` is root-only,
  no python `evdev`, session is Wayland. No Lua/script engine in the CLI tools (the only `.lua` is a legacy
  `export-toonz.lua` for an old exporter).
- Blender 5.3 Grease Pencil is the best agent-drivable choice for 2D hand-drawn animation: stroke data, frames
  and render are all scriptable headless (verified, sample below). Krita is second (CLI export of animation
  exists, python API exists, but cannot run headless on this AppImage and the document format is fiddly).
- Recommendation: use Blender GP for agent-authored hand-drawn passes; keep OpenToonz for the human-in-the-loop
  workflow (owner draws/animates in the GUI, agent prepares inputs and batch-renders with `tcomposer`).

## OpenToonz investigation (evidence)

Install: flatpak `io.github.OpenToonz` 1.8.0. Binaries (inside
`/var/lib/flatpak/app/io.github.OpenToonz/x86_64/stable/active/files/bin/`): `opentoonz`, `tcomposer`,
`tcleanup`, `tconverter`, `tfarmserver`, `tfarmcontroller`. Run via
`flatpak run --command=tcomposer io.github.OpenToonz ...`.

`tcomposer` usage (from its own `-help` error):
`tcomposer srcName [-o dstName] [-range from to | -frame fr] [-step n] [-shrink n] [-multimedia n] [-nthreads n] [-TOONZROOT ...] [-TOONZPROJECTS folderpath] ...`.
The GUI itself has no command-line scripting beyond opening a scene file (`OpenToonz ... filePath`).

Findings, in the order I hit them:

1. **tcomposer hangs forever on a relative scene path.** `tcomposer proj/scenes/t.tnz` prints `Loading t` and
   then spins at 100% CPU, even for a garbage file. `strace -f -p` shows an endless
   `access("scenes.xml", F_OK) = -1 ENOENT` loop: it walks up the path looking for the scene-folder cast file and
   never terminates on a relative path. Fix: pass an ABSOLUTE scene path. Always wrap in `timeout`.
   (Also needs `QT_QPA_PLATFORM=offscreen`; stdin from /dev/null.)
2. With an absolute path, a project is picked up from `-TOONZPROJECTS <dir>/sandbox/sandbox_otprj.xml`
   (my guessed project XML was accepted: log shows `project: sandbox`), but the default output `+outputs`
   still resolved to `~/.config/OpenToonz/stuff/sandbox/outputs/` (flatpak user config), so renders land there.
   I removed my stray test output from there.
3. Empty scene `<tnz framecount="0" version="71.1"></tnz>` loads and renders:
   `Generating /home/pkhunter/.config/OpenToonz/stuff/sandbox/outputs/m1.tif` (see
   `game/art/concepts/cards/measured_cut-rig/opentoonz-trial/minimal_empty_scene.tnz`). `<properties>` with
   `<cameras>` and `<outputs>`, and `<xsheet><columns/></xsheet>` also parse (output path `"+outputs/out..png"` accepted).
4. **Any `<level>` fails.** `<levelSet><levels><level id="1" name="bg">...</level></levels></levelSet>`
   returns `File: .../x.tnz:1  expected begin tag` (exit 254), even for an empty `<level/>`. Evidence that
   `level` is a registered persistent name (other names return `unable to create a persistent 'simpleLevel'`);
   `paletteLevel` parses. Unquoted path text gives `expected end tag` instead, quoted gives `expected begin tag`.
   Tried: attribute orders, info before/after path, self-closing and explicit `<info>`, versions 70.1-75.0 and 1.19,
   nested `<level>`. None loaded. The real nesting/attributes (TXshSimpleLevel save format) are not documented
   in the install, `strings` on `libtoonzlib.so` only gives tag names (`info`, `path`, `scannedPath`, `dpix`,
   `dpiy`, `dpiType`, `type`, `subsampling`, `cell`, `levelColumn`, `cells`, `fxnodes`, `pegbars`), not structure.
   My last attempt is kept at `.../opentoonz-trial/attempt_level_scene.tnz.txt`.
5. GUI automation: `xdotool ydotool wtype dotool` all absent; `/dev/uinput` is `crw-rw---- root`; python `evdev`
   missing; Wayland session. Not installable under the task rules. Launching the GUI works
   (`flatpak run io.github.OpenToonz` started, but needs a human).
6. Cleanup/convert tools: `tcleanup` needs a project plus cleanup settings; `tconverter` converts level files.
   Neither is a route to author a scene.

What would unblock it (next agent, 30-60 min): have the owner open OpenToonz once, import
`fx/fx_smear_0N.png` as a sequence (File > Load Level), save the scene as a `.tnz` into the repo. That one
real file gives the exact `<level>` / `<cell>` schema; after that an agent can template it with python
(swap paths/frame counts) and batch-render with `pipeline/src/assets/animation/opentoonz/tcomposer_probe.py`.

## Human-in-the-loop OpenToonz workflow (what to prepare)

Agent prepares: numbered sequences `name.0001.png` (copy the 4 fx frames, alpha preserved, 864x1152),
background `measured_cut-locked.jpg`, a project folder with `scenes/ extras/ outputs/`, camera 864x1152 at 12 fps.
Owner does in GUI: Load Level for bg (1 cell, held) and the sequence (columns above bg), draw/adjust smear
timing on the Xsheet, optionally redraw frames with the vector/toonz raster brush, Save Scene, then render
(Render > Output Settings, PNG 32-bit). Agent then re-renders in batch with `tcomposer <abs.tnz> -TOONZPROJECTS <dir>`.
Alpha caveat: set output format PNG with 32 bpp (my guessed `<bpp>32</bpp>` parsed).

## Krita vs Blender Grease Pencil

Krita 5.3.4.1 (`~/Downloads/Apps/krita-5.3.4.1-x86_64.appimage`):
- CLI: `--new-image`, `--export`, `--export-sequence` (animation to numbered files), `--export-filename`.
- Python API exists (Document animation range, fps, node keyframes), plus an MCP `krita_*` tool set in this
  environment (layers, strokes, fills, export_layers). The repo already has `measured_cut-locked-rig.kra`.
- Limits: the AppImage offers only the `xcb` Qt platform (`QT_QPA_PLATFORM=offscreen` fails:
  `Could not find the Qt platform plugin "offscreen"`), so it needs a display; keyframe authoring through the API
  is fiddly; real drawing via brush strokes is stroke-by-stroke screen painting.

Blender 5.3.0 (`~/Downloads/Apps/blender-5.3.0-linux-x64/blender`), Grease Pencil v3:
- Fully headless (`blender -b --python`). Verified: `bpy.data.grease_pencils.new`, `layers.new`,
  `frames.new(n).drawing`, `drawing.add_strokes([n])`, per-point `position/radius/opacity`; render with
  Workbench and `film_transparent` gives RGBA PNG per frame in about 0.1 s each on CPU.
- Result: `pipeline/src/assets/animation/opentoonz/gp_trial.py` draws 3 hand-placed double-arc smears, outputs transparent
  PNGs; composite over the locked still in `opentoonz-trial/blender_gp_strip.jpg` (frames 1-3, 50% size).
  Looks like genuine ink strokes with pressure taper; arcs are dark rather than the cream I set
  (material colour not picked up by Workbench vertex colour; set vertex colour or use Eevee/stroke colour attribute).
- It is the same toolchain as the existing `pipeline/src/assets/animation/blender/` scripts, so no new dependency.

Recommendation: Blender GP for agent-driven hand-drawn animation (scripted strokes, onion-skin-free but
deterministic, transparent PNG out, CPU only). Krita for owner-directed painting passes. OpenToonz only once a
real owner-saved `.tnz` template exists.

## Files

- `pipeline/src/assets/animation/opentoonz/tcomposer_probe.py` safe headless tcomposer wrapper (absolute path, timeout, offscreen).
- `pipeline/src/assets/animation/opentoonz/gp_trial.py` Blender GP trial.
- `game/art/concepts/cards/measured_cut-rig/opentoonz-trial/` sample outputs and failed `.tnz` attempts (under 200 KB).

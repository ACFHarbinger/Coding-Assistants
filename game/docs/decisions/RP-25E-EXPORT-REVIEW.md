# RP-25E Export Path Review

Date: 2026-10-30. RP-25A correction of the RP-25E paper review (#45).

## Linux

The export path exists in `game/tools/export/export_linux.sh` and the Linux
preset in `game/export_presets.cfg`. `godot-game.yml` builds the debug
GDExtension and runs headless tests; it does **not** export or distribute a
Linux playtester build. Extension and packed-catalog tests are not evidence
that the release export was executed successfully.

The export script requires a matching Godot export template. It never downloads
templates. On this host, the default `~/.local/share/godot/export_templates/4.7.2.stable/`
was absent during RP-25A. No custom template location was supplied or verified.

Only `game/build/bin/libgodot-cpp.linux.template_debug.x86_64.a` was present.
A release archive named `libgodot-cpp.linux.template_release.x86_64.a` enables
the isolated release extension build. Without it, the script explicitly copies
an existing debug extension as a fallback; it does not rebuild godot-cpp.
A missing release archive is therefore a release-link limitation, not an absolute
blocker for the fallback. No export or template download was performed for this review.

## Windows

`game/rogue_play_core.gdextension` declares a Windows DLL path, but the repository
has no Windows export preset or Windows export script. `game/BUILD_CPP.md` does
not document a Windows build and `godot-game.yml` has no Windows runner.
A Windows toolchain, matching Godot templates, and a built DLL remain unverified.
The absence of a tracked DLL alone is not proof that a local DLL cannot exist:
`game/bin/` is ignored. This audit does not establish that Windows cannot build.

## Acceptance status

#45 stays open. Linux and Windows distribution, plus collection of crash and
telemetry files from playtester sessions, are not evidenced by these build
scripts or CI smoke tests. No production-readiness claim is supported here.

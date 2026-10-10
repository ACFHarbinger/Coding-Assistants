# Skill: Playtester Build (Linux and Windows)

Roadmap week 4 needs playtester builds with crash and telemetry collection (issue #45). Mobile builds are out of scope until after 1.0.

1. Confirm the gate: G3 (both prototypes digital, telemetry parses) is passed or the owner has approved an early build.
2. Build the GDExtension for Linux and for Windows; confirm the `.gdextension` paths match the binaries in `game/bin/`.
3. Export the Godot project for each platform. Create the export presets in `game/export_presets.cfg` fresh; the old Android preset was removed in KEEP-WIPE-001.
4. Smoke-test each build on a clean machine: launch, play one fight, quit, check the telemetry JSONL file.
5. Record the version, the commit, and the Godot version in the playtest notes. Do not upload anywhere without owner approval.

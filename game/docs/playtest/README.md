# Playtest build (Linux)

Planned week-4 playtest binary for P-A and P-B. Testers run a local Linux x86_64 export. Nothing is uploaded.

## Review status (RP-11)

**Not ready to distribute.** Export templates are absent, so no exported binary
has been verified. The catalog bridge globalizes `res://` and uses filesystem
reads, which cannot read card JSON inside the embedded PCK. It needs a resource
reader plus a smoke test with cards available only inside a pack.

The extension build branch also remains blocked: building `rogue_play_core` in
the existing CMake tree can rebuild its godot-cpp dependency, and the presence
of a release archive does not switch the configured linkage to release. Use
an explicitly imported prebuilt library in an isolated build before claiming
the no-godot-cpp-build guarantee. Do not distribute an export until these pass.

## How a tester runs it

1. Unpack the folder that contains `rogue-play.x86_64`.
2. Mark it executable if needed: `chmod +x rogue-play.x86_64`.
3. Run `./rogue-play.x86_64`.
4. On the main menu, pick **P-A Allure** or **P-B Stance**, then play. **Grey-box fight** is the same as P-A (kept for smokes).
5. Settings → Gameplay shows the telemetry folder and an **Open telemetry folder** button.

The menu line `Version: …` is `RulesCore.version()`, the playtest stamp (`0.1.0-playtest` in an export, `dev` in the editor), and the short git commit baked at export.

Headless check of a packed build:

```bash
./rogue-play.x86_64 --headless --script res://scripts/playtest_smoke.gd
```

That script opens the main menu and starts one P-A fight.

## What is recorded (no personal data)

| File | Where | Contents |
| --- | --- | --- |
| `<run_id>.jsonl` | `user://telemetry/` | Schema-1 combat telemetry: seed, deck id, card ids, Allure, stance, outcomes. No account, no machine name, no IP. The only clock value is `started_at` on `run_start`. See `game/docs/telemetry-v1.md`. |
| `crash_note.txt` | same folder | Last 200 lines of the engine log, written if Godot delivers a crash notification to scripts. |
| `godot.log` | `user://logs/godot.log` | Engine print/error log (file logging is on in this project). |

On Linux those `user://` paths are usually:

```
~/.local/share/godot/app_userdata/Rogue Play/telemetry/
~/.local/share/godot/app_userdata/Rogue Play/logs/godot.log
```

If a crash note is missing, send `godot.log`. Godot does not guarantee that GDScript receives an unhandled-script-error hook; the note is best-effort.

## How the owner builds it

```bash
# Godot 4.7.2 recommended (CI pin). Templates must already be installed.
GODOT=/path/to/Godot_v4.7.2-stable_linux.x86_64 just export-linux
```

`game/tools/export/export_linux.sh` reads `GODOT` and optional `GODOT_EXPORT_TEMPLATES`. Output is `game/build/export/` (gitignored). The intended contract is to never build godot-cpp (not yet guaranteed; see review status). It attempts to rebuild `rogue_play_core` in release only when `game/build/bin/libgodot-cpp.linux.template_release.x86_64.a` already exists; otherwise it ships the existing debug-linked extension and prints that.

If export templates for this Godot version are missing, the script exits 2 and prints the exact `curl` / `unzip` install into `~/.local/share/godot/export_templates/<version>/`. It does not download them.

## Windows (owner decision)

A Windows playtest needs a second godot-cpp build (`windows.template_release.x86_64`) and a Windows export preset. That is a separate owner decision. This task does not attempt it.

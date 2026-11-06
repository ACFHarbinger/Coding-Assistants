# Playtest build (Linux)

Session protocol (blank; no session has been run): [PROTOCOL.md](PROTOCOL.md). Complete playtester pack (briefing, protocol, survey, consent note): [docs/playtest/](../../../docs/playtest/README.md).

Planned week-4 playtest binary for P-A and P-B. Testers run a local Linux x86_64 export. Nothing is uploaded.

## Review status

**Not ready to distribute.** Export templates for Godot 4.7.2 are not installed
here, so no exported binary has been verified. Catalog loading from a packed
`.pck` is fixed and covered by `packed_catalog_smoke.gd` (RP-12C). Do not
distribute an export until a real export has been smoked.

The extension step no longer builds inside the main CMake tree. If
`game/build/bin/libgodot-cpp.linux.template_release.x86_64.a` and the existing
godot-cpp headers are present, `export_linux.sh` configures
`game/build/export-release/` and imports that archive. That project does not
fetch or compile godot-cpp. This machine has no such release archive, so that
build has not been run. Without it, the script copies the existing debug
`librogue_play_core.so` and does not invoke CMake. Either way the library is
written to `game/bin/librogue_play_core.linux.template_release.x86_64.so`, the
release entry in `rogue_play_core.gdextension`; the debug library the editor
loads is not replaced.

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

`game/tools/export/export_linux.sh` reads `GODOT` and optional `GODOT_EXPORT_TEMPLATES`. Output is `game/build/export/` (gitignored). It never fetches or builds godot-cpp. A release archive is imported by `game/tools/export/CMakeLists.txt` into `game/build/export-release/`. Otherwise it copies the debug extension that is already built. `scripts/build_stamp.json` is backed up for the export and restored on every exit, including failure. A missing debug `.so` exits 2 and prints `nice -n 19 cmake --build game/build --target rogue_play_core -j 2`.

If export templates for this Godot version are missing, the script exits 2 and prints the exact `curl` / `unzip` install into `~/.local/share/godot/export_templates/<version>/`. It does not download them.

## Windows (owner decision)

A Windows playtest needs a second godot-cpp build (`windows.template_release.x86_64`) and a Windows export preset. That is a separate owner decision. This task does not attempt it.

## Tester bundle

From the repository root, after a local session:

```bash
just playtest-bundle
```

The command does not build or download anything. It writes `playtest-bundle.zip` in the current directory and prints that path. If the Godot user directory does not exist, it exits non-zero and writes nothing. It does not run `git` and it does not read a local Godot binary.

That directory is `user://` for the project name `Rogue Play`:

- Linux: `${XDG_DATA_HOME:-$HOME/.local/share}/godot/app_userdata/Rogue Play`
- macOS: `~/Library/Application Support/Godot/app_userdata/Rogue Play`
- Windows: `%APPDATA%/Godot/app_userdata/Rogue Play`

On startup the game reads the packed `res://scripts/build_stamp.json`. When that file has a non-empty `commit`, it writes `user://build_stamp.json` with `commit`, `commit_full` when present, `godot`, `os`, `built_at`, and `configuration`. A development run with no packed commit does not invent a commit. It removes any previous `user://build_stamp.json`, so a bundle taken after that launch is labeled `collected from a development checkout`. The About page shows the same line as the log: commit, Godot version, OS, build time, and configuration.

The zip contains only these entries, and only when the source file exists:

| Entry | Source |
| --- | --- |
| `logs/godot.log` | `user://logs/godot.log` |
| `telemetry/<file>.jsonl` | Every `.jsonl` file under `user://telemetry/`, only when `[telemetry] enabled=true` |
| `settings.cfg` | `user://settings.cfg`, after the identifier strip below |
| `build_info.json` | Runtime stamp fields, or development-checkout unknowns |

`build_info.json` is taken only from `user://build_stamp.json`. When that file is missing or has no commit, `source` is `collected from a development checkout`, `commit` is `unknown`, and `godot_version`, `os`, `built_at`, and `configuration` are `unknown`. When the stamp has a commit, `source` is `runtime stamp`, `commit` is `commit_full` or else `commit`, and `godot`, `os`, `built_at`, and `configuration` are copied (`godot` is stored as `godot_version`). `telemetry_included` is true only when the opt-in is on. `telemetry_note` is `included because the opt-in is on` or `excluded because the opt-in is off`.

The game writes new telemetry only while opted in. Turning the opt-in off does not delete earlier JSONL files. The bundle omits every `.jsonl` unless `settings.cfg` has `[telemetry] enabled=true`. If no telemetry files exist, or the opt-in is off, the command exits 0 and the zip has no telemetry members. The flag is stored as `[telemetry] enabled` in `user://settings.cfg`.

Settings identifiers are removed before the file is packed. A key is dropped when its name contains `hostname`, `username`, `user_name`, `machine`, `device`, `email`, `guid`, or `uuid`, or when the name is exactly `host`, `user`, or `name` (any case). A value that contains the home directory, or an absolute path outside the user directory, is dropped. An absolute path inside the user directory is rewritten to `user://` plus the relative path. The `[telemetry] enabled` flag is kept.

Nothing outside `user://` is included. A symlink that resolves outside the user directory is not followed, and a file whose resolved path is outside it is not copied. The raw `build_stamp.json` is not a zip member. The zip filename is always `playtest-bundle.zip`. It has no host name, user name, or home path. A stamp field that contains the home directory or host name is stored as `unknown` instead.

### Review limitations (RP-26I)

`build_info.json` is the stamp the running game copied into `user://`, not the checkout `HEAD` and not a local Godot `--version` probe. A session that never wrote `user://build_stamp.json`, or whose later development launch removed one, is labeled `collected from a development checkout` with `unknown` version fields. That label is not a commit.

The identifier stripping applies to `settings.cfg`; logs and telemetry are copied verbatim. Engine errors can contain filesystem paths. No claim of anonymizing the entire archive follows from stripping settings keys. Opting out leaves JSONL files on disk and keeps them out of the zip. Opting back in packs the `.jsonl` files that are still there, including earlier opted-in sessions.

## CI export

`.github/workflows/playtest-export.yml` is dispatch-only (`workflow_dispatch`). It does not run on push or pull request, and it is not part of the default game CI path. This workflow has not been executed.

The Linux job runs on `ubuntu-latest`. It installs cmake, ninja, g++, git, and unzip, then configures and builds only `rogue_play_core` the same way `godot-game.yml` does (`cmake -S game -B game/build -G Ninja -DCMAKE_BUILD_TYPE=Release`, then `cmake --build game/build --target rogue_play_core -j 2`). It copies that debug `.so` into `game/bin`. Godot 4.7.2 and its export templates are installed on the runner. `export_linux.sh` does not download them. The job sets `GODOT` to that binary and `GODOT_EXPORT_TEMPLATES` to the installed template directory, then uploads `game/build/export`.

The Windows extension cannot actually be built from this CMake tree. `game/CMakeLists.txt` produces `rogue_play_core` only by fetching and compiling godot-cpp. `game/tools/export/CMakeLists.txt` only imports a prebuilt Linux archive and defines `LINUX_ENABLED` and `UNIX_ENABLED`. `rogue_play_core.gdextension` expects `res://bin/librogue_play_core.windows.x86_64.dll` for both the Windows debug and release lines, and nothing here writes that DLL without a godot-cpp rebuild or a new toolchain. No mingw toolchain and no godot-cpp FetchContent override were added. The Windows job on `windows-latest` therefore does not run that CMake. `game/tools/export/export_windows.sh` never fetches or builds godot-cpp, never downloads templates, writes a playtest stamp with no hostname only when a DLL is already present, and restores or deletes `game/scripts/build_stamp.json` on every exit. If the DLL is missing it exits non-zero and prints the reason above. The job does not upload a Godot-only zip.

The Windows preset is named `Windows`. Godot 4.7's platform id for that exporter is `Windows Desktop`, the architecture is `x86_64`, and the export path is `build/export/rogue-play.exe`. Its include and exclude filters match the Linux preset. `export_windows.sh` selects the preset name `Windows`.

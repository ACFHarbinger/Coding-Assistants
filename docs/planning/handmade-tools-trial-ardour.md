# Hand-made tools trial: Ardour 9.10.0 (Flathub)

Date 2026-11-24. Agent: Kimi (Fernandes's), issue #152. Question from the owner:
can agents use a real DAW for the game's audio, "written up like the Krita one"
(`docs/planning/handmade-tools-trial-krita.md`). Install from Flathub was
owner-approved (roadmap lane 3.4).

## Setup

```bash
flatpak install -y flathub org.ardour.Ardour   # 8 packages, ~1 min
flatpak run org.ardour.Ardour -v               # Ardour9.10.0 (built using 9.10, GCC 16.2.0)
```

- Desktop launch works on this machine's `:0`; no `xvfb` installed, but none
  was needed for the version/startup check.
- Startup prints a **memlock warning** (JACK real-time memory locking):
  "Your system has a limit for maximum amount of locked memory!" — cosmetic for
  our non-JACK use (we will not run JACK; Ardour talks to PulseAudio/PipeWire
  fine for mixing), but note it in any future session recipe (`ulimit -l` is
  controlled by `/etc/security/limits.conf`).

## What works without a display

- Version/startup check (`-v`, `--help`).
- The flatpak ships `ardour` plus helper binaries; there is **no headless
  session-creation or render CLI** in Ardour 9.x (sessions are made in the GUI;
  `ardour --new` does not exist). Non-interactive audio work stays with ffmpeg
  (`.agent/skills/ffmpeg-audio/SKILL.md`).

## MCP / scripting surface

- **No Ardour MCP bridge exists** in the owner's Coding-Assistants repo
  (checked `crates/mcp/`: ableton, aseprite, blender, clipstudio, godot, krita,
  opentoonz, unity, unreal — no ardour) and none is known upstream.
- Ardour's scriptable surface is **Lua** (Session > Scripting) plus a full
  **OSC** control surface. An agent bridge would be a thin OSC/Lua adapter in
  the ableton-bridge pattern — proposed as a follow-up if the owner actually
  mixes in Ardour (the SFX kit is ten files; a GUI pass by the owner is cheaper
  than a bridge).

## Trial outcome (honest)

Install and launch: **PASS**. Asset production: **deferred to the owner** —
the real trial is a 10-minute session: import `game/assets/audio/sfx/*.wav`
+ `game/assets/audio/vo/*.wav` onto tracks, check levels against the README's
recipe notes (target SFX ≈ -18 LUFS), export a mix, and judge by ear. Nothing
was auto-created in a GUI we cannot see; the version check is the only thing
that ran against the live desktop.

Licence note: Ardour is GPL-2.0+; the flatpak is a **content tool** (the game
ships WAV/OGG exports, never Ardour code) — same posture as FFmpeg.

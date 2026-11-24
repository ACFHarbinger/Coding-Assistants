## Bus layout and SFX kit (v0)

**Date:** 2026-11-24 · **Author:** Kimi (Fernandes's) · **Issue:** #151

- `../default_bus_layout.tres` — four buses: `Master` → `Music` / `SFX` / `UI`.
- `../scripts/audio/sfx_player.gd` — `SfxPlayer` helper: `play(name)` on the
  SFX bus, `play_ui(name)` on the UI bus; streams are cached, missing files
  log an error and return false (never crashes a scene).
- The ten WAVs below are procedural (jsfxr-style synth recipes in
  `pipeline/src/assets/audio/gen_sfx.py`, stdlib only — no samples, deterministic).
  Regenerate with `python3 pipeline/src/assets/audio/gen_sfx.py`.

| File | Bus | Recipe |
| --- | --- | --- |
| `click.wav` | UI | 1.8 kHz blip, 18 ms decay |
| `hover.wav` | UI | 700 Hz soft tick |
| `card_draw.wav` | SFX | rising square chirp + noise |
| `card_play.wav` | SFX | pitch-drop thump + snap |
| `hit.wav` | SFX | low sine drop + noise burst |
| `block.wav` | SFX | 140 Hz square thud |
| `heal.wav` | SFX | rising 620→1000 Hz shimmer |
| `coin.wav` | SFX | two-tone 1.3/1.76 kHz ping |
| `victory.wav` | Music | C5-E5-G5-C6 arpeggio |
| `defeat.wav` | Music | falling detuned drone |

All are placeholders the owner judges by ear; replace per sound by dropping a
new WAV over the file (keep the name) or add a recipe to the generator.
22050 Hz mono 16-bit; `game/tests/audio_smoke.gd` plays all ten through the
buses headless.

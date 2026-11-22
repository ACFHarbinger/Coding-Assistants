# Rogue Play desk

Tauri shell for the control service in `control/`. The window loads the React
app and the app talks only to `http://127.0.0.1:8877`.

```bash
just dashboard            # API + Tauri
just dashboard-browser    # API + Vite at http://127.0.0.1:5177
cd dashboard && npm run tauri:build
```

`src-tauri/` is the Rust shell. `src/` is the React UI. `benchmark/` times a
small render helper. The control API is not started by Tauri itself; `just dashboard`
starts it first.

## Clips & assets

The **Clips & assets** screen (Art Review & Blind) browses `temp/renders/clips`,
`game/art/concepts` and `temp/renders/models` read-only. Clips get frame stepping,
slow motion, a loop switch, side-by-side compare and the take record beside them;
stills open full size; `.glb` models open in a dependency-free orbit viewer
(geometry and base colour only). Your verdict (keep / maybe / reject, a note, and
"I watched every frame") is appended to `media/verdicts.jsonl` in the data folder.
The desk never writes to a media root and never decides for you. Godot loads only
Theora `.ogv`; the browser build plays the generator's `.mp4` as well.

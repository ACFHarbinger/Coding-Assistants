# Rules for art, animation and asset tools

1. **Resolve tools with `.agent/tools/find-tool.sh`**, never a remembered path or version.
2. **Headless first.** Blender `-b`, Inkscape CLI, Krita `--export`, ffmpeg and OpenToonz `tcomposer` run without a window. Open a GUI only when the owner asked to see it. Never leave a tool process running after the task.
3. **Sources vs outputs.** Editable sources (`.blend`, `.kra`, `.svg`, `.tnz`) go beside the asset they produce under `game/art/`; renders, scratch exports and test takes go under `temp/renders/` (gitignored). Never commit a file over ~5 MB without asking.
4. **Engine formats only reach the game.** Images: PNG/JPG. Video: Ogg Theora `.ogv` (see `skills/video-ogv`). 3D: `.glb`. Vector: `.svg` stays a source; export PNG at the size the game uses.
5. **Provenance.** Every asset that came from a generator or a third-party file gets a row in `game/art/ai-register.csv` or a licence note; hand-made work says "hand-made" and names the tool and version. Unknown licence = not shippable.
6. **Tiers.** A new asset is a draft. Only the owner promotes to a tier or locks a still. Clips follow `docs/planning/video-assets-roadmap.md` (source must name a tier).
7. **One GPU generator at a time.** Blender Cycles/EEVEE-GPU renders, ComfyUI runs and Krita AI jobs all count. Take the lock the clip runner uses (`clip_run.py`) or ask on the bus.
8. **Owner watches every frame.** Metrics and reviews are advisory. Say "pre-check" not "approved".
9. **Protected content.** Filtering/screening files and tag/prompt screening belong to Kimi and Mistral only. Prompts you write pass the stills deny-file guard (run it).
10. **Be honest about what ran.** Report the command, the exit code and the output file's size/dimensions; say when something was not run.
11. **Ask for review through a dashboard task**, not chat: `PYTHONPATH=control python3 -m src.main task add ...` (AGENTS.md section 7). Name what to look at, which files, and what judgement you need; use `--item <worktree>:<path>` (the main checkout is `main`). Read rejection notes before the next batch.

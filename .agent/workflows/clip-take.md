# Workflow: one clip take (Wan 2.2 local, image-to-video)

Standard route (owner decision 2026-11-22): local Wan 2.2 14B, plain I2V first, fast 4-step branch first, 20-step branch for keepers. First/last-frame only if quality needs it.

1. Pick the cell in `game/tools/art/comfyui/clips/` (sheet id, beat, locked still). Source must name a tier (measured_cut, sparring-kiss ok; afterglow/tempt out).
2. Prompt file under `clips/prompts/`; run the deny-file guard and `banned_tags.check()`. Say what the prompt tests in one line.
3. Owner-go. Then one generator at a time: `clip_run.py --owner-go` (takes the GPU lock, patches the vendored workflow, writes take record, converts to `.ogv`, runs metrics). Fast branch first.
4. Contact sheet / strip of the take; `clip_metrics.py --final --still <still> take.ogv`.
5. Hand to a reviewer who did not generate it (pre-check, advisory), then the owner judges in the dashboard Review screen. Verdicts: keep / maybe / reject.
6. Only after an owner `keep`: 20-step branch, then manifest row (`import_path`, tier-named source), register row.
Optional first/last-frame: make an end still in Krita (`skills/krita`) from a **copy** of the locked still, change only the pose, owner approves the still before use.
Failures seen: short prop grows (use length-locked / prop-lock wording); too-tight prompts make the take barely move (low flicker is not success).

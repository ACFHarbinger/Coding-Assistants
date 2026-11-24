# Workflow: one clip take (Wan 2.2 local, image-to-video)

Standard route (owner decision 2026-11-22): local Wan 2.2 14B, plain I2V first, fast 4-step branch first, 20-step branch for keepers. First/last-frame only if quality needs it.

1. Pick the cell in `game/tools/art/comfyui/clips/` (sheet id, beat, locked still). Source must name a tier (measured_cut, sparring-kiss ok; afterglow/tempt out).
2. Prompt file under `clips/prompts/`; run the deny-file guard and `banned_tags.check()`. Say what the prompt tests in one line.
3. Owner-go. Then one generator at a time: `clip_run.py --owner-go` (takes the GPU lock, patches the vendored workflow, writes take record, converts to `.ogv`, runs metrics). Fast branch first.
4. Contact sheet / strip of the take; `clip_metrics.py --final --still <still> take.ogv`.
5. Hand to a reviewer who did not generate it (pre-check, advisory), then the owner judges in the dashboard Review screen. Verdicts: keep / maybe / reject.
6. Only after an owner `keep`: 20-step branch, then manifest row (`import_path`, tier-named source), register row.
   First promotion done (T162, 2026-11-23): keeper `measured-cut_blade-ready_idle-alert_seed7_fast.ogv` — owner keep ts 1795444649 ("We finally have a winner!"); its 20-step branch ran and was rejected ts 1795450772 ("Arm movement too stiff and unatural"), so the fast take is the keeper. Manifest row `clip.measured-cut.idle-alert` (locked, sha256 + provenance row `clip.measured-cut.idle-alert` in provenance.jsonl, source.still `game/art/concepts/cards/measured_cut-locked.jpg` whose ai-register row names T0), ogv committed at `game/assets/clips/measured-cut_idle-alert_seed7_fast.ogv`, take records validated with `take_record.py`.
   Second promotion (2026-11-24): strike idle seed-5 takes `clip.strike.idle-alert` / `clip.strike.idle-breeze` (loop-crossfaded `.loop.ogv`, `game/assets/clips/strike_idle-*_seed5_fast.ogv`). Owner keep is on the roster montages (ts 1795489750, 1795495681 "I love S5 in particular"), not on a per-take row, and the note does not say which prompt, so both seed-5 takes were promoted.
Optional first/last-frame: make an end still in Krita (`skills/krita`) from a **copy** of the locked still, change only the pose, owner approves the still before use.
Failures seen: short prop grows (use length-locked / prop-lock wording); too-tight prompts make the take barely move (low flicker is not success).
Sprint-25 verdict (see sprite-rig-2d.md): a full-body swing distorts her in Wan 2.2 on BOTH branches (fast = point-cloud texture noise, 20-step = body/face distortion; owner rejects ts 1795387531/1795387534 and 1795398547/1795398568). Do not ask Wan for large body motion — build the attack as a 2D cut-out rig (`sprite-rig-2d.md`, T136-T140) and use Wan only for subtle loops on the locked still.

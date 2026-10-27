# Playtest protocol (week 4)

Blank packet for gate G4. **No session has been run.** No tester names, scores, notes, or `HOOK-001` decision belong in this file. Do not write `game/docs/decisions/HOOK-001.md` from this packet.

Source: `docs/moon/ROADMAP.md` (week 4 and §6, "A/B and playtest protocol"). Survey: [survey.md](survey.md). Owner cross-play, separate from the friend sessions: [cross-play.md](cross-play.md).

## Design

- Within-subject: each tester plays both prototypes, P-A Allure and P-B Stance.
- Counterbalanced order: half the testers play P-A first (then P-B). The other half play P-B first. Assign that order before anyone plays. With an odd headcount the split cannot be equal; write the split in the table before the first run. Do not change an order after seeing play.
- 3 runs per prototype (3 per condition), then the five-question survey.
- 3–5 adult testers. The assignment table has five rows and stays empty until the owner fills it.
- Write the hypothesis and the metric in the blanks below before the session. If those blanks are empty, the session has not started.
- Nothing adaptive runs hidden. Any assist is visible and can be switched off.

Bots answer "is it broken?". Humans answer "is it fun?". Bot runs (the sim harness, EXP-001) are not this log. Do not copy bot win rates in as tester scores. The sample is tiny: report medians, show every data point, and treat the result as direction, not proof.

## Before the session

### Hypothesis

_(empty — fill in before the first run)_

### Metric

_(empty — fill in before the first run)_

The scoring key after a real session is the gate G4 pass lines in [survey.md](survey.md). Those lines are the key, not results.

## Assignment

Five rows, all empty. Use a slot id if you must label a row. No names, contact details, or other personal data.

| Slot | First prototype (P-A or P-B) | P-A runs (of 3) | P-B runs (of 3) |
| --- | --- | --- | --- |
|  |  |  |  |
|  |  |  |  |
|  |  |  |  |
|  |  |  |  |
|  |  |  |  |

## After each session

Collect telemetry locally. Do not upload it. Files contain no account, no machine name, and no IP. The only clock value is `started_at` on `run_start`. Field tables: `game/docs/telemetry-v1.md`.

| File | Where |
| --- | --- |
| `<run_id>.jsonl` | `user://telemetry/` |
| `crash_note.txt` | `user://telemetry/` (same folder) |
| `godot.log` | `user://logs/godot.log` |

`crash_note.txt` is the last 200 lines of the engine log, written if Godot delivers a crash notification to scripts. If that note is missing, send `godot.log`. Godot does not guarantee that GDScript receives an unhandled-script-error hook; the note is best-effort.

On Linux those `user://` paths are usually:

```
~/.local/share/godot/app_userdata/Rogue Play/telemetry/
~/.local/share/godot/app_userdata/Rogue Play/logs/godot.log
```

Settings → Gameplay shows the telemetry folder and an **Open telemetry folder** button. Build and crash notes for the export are in [README.md](README.md).

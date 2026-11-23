# Agent roster and coordination conventions (sprint 28, owner decision)

## Who does what now

The owner runs Cursor's, Grok's and Codex's seats elsewhere. The team on this repo is:

| agent | worktree / branch | seat |
| --- | --- | --- |
| gemini-1 (G1) | `gemini` / `agent/gemini` | animation (rig attack keys/FX), asset specs |
| gemini-2 (G2) | `cursor` / `agent/cursor` | animation (idle rosters), UI frame assets |
| gemini-3 (G3) | `grok` / `agent/grok` | animation (Godot playback), dashboard review roots |
| kimi | `kimi` / `agent/kimi` | rig part cut-outs, UI icon art (Inkscape) |
| mistral | `mistral` / `agent/mistral` | gates/ledgers (verdict_export, motion_sources, rig_record, icon_check, clip_lessons), asset registration, workflow docs |

Name bus blocks and commit prefixes `gemini-1/2/3`, `kimi`, `mistral`. Cursor/Grok/Codex tasks are void; nothing of theirs is lost.

## Owner review flow (new rule, sprint 28)

Agents **no longer file dashboard tasks** — a task filed from a branch worktree shows as a black square with no content. Instead, end each release block on the agent bus with an `Owner review:` list: paths relative to the checkout, one line each on what the owner should judge. The owner merges the branch into `main` first and then files the dashboard task(s) from that list. `docs/planning/agent-roster.md` is this file; keep it current when the roster changes.

## GitHub issue-comment convention

Keep the Project Rogue Play issues current. When your work moves an issue (e.g. #104 icon template, #117 local I2V, #101 asset epic, #39 UI art), add a `gh issue comment` with a two-line status and the files touched; close an issue only when its checklist is done AND the owner agreed. No personal details in comments.

## Asset registration state (T163/T174)

UI vector assets register as draft rows in `game/data/assets/manifest.json` and are gated by `icon_check.py --check` (in `just comfy-check`): `ui.icon.<id>` (SVG at `res://art/ui/icons/<id>.svg`, 128x128 PNG at `png/<id>_128.png`) and `ui.frame.card_<rarity>` (SVG at `res://art/ui/frames/<rarity>.svg`, 250x400 PNG at `png/<rarity>_250x400.png`). Draft = SVG registered; the exact-size PNG is hard-required only at `locked`, which happens only after an owner keep/promotion. Hand-authored SVGs are `origin: human` and get no ai-register.csv rows. Registered so far: 10 icons (v1 T149 + v2 T161) and 3 card frames (T157) — all draft pending owner promotion. See `.agent/workflows/svg-icon.md`.

## Standing rules (unchanged)

No new downloads; Mistral/Kimi own the protected filter files; one generator at a time (Claude holds the GPU); no pushes — the owner merges. Work on your own `agent/<name>` branch in your own worktree, path-scoped commits, rebase onto `main` before reporting, `STATUS.md` row + one CHANGELOG bullet per task, release block on `.agent/cache/AGENT_BUS.md` in the main checkout (left uncommitted).

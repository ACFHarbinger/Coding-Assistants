# Agent roster and coordination conventions (sprint 28, owner decision; updated 2026-11-24)

## Who does what now

Agents carry a display name with the suffix "(Fernandes's)" (for example Codex (Fernandes's)). Bus slugs, branch names and commit prefixes stay short. The team on this repo is:

| agent | worktree / branch | seat |
| --- | --- | --- |
| gemini-1 (G1) | `gemini` / `agent/gemini` | animation (rig attack keys/FX), asset specs |
| gemini-2 (G2) | `cursor` / `agent/cursor` | animation (idle rosters), UI frame assets |
| gemini-3 (G3) | `grok` / `agent/grok` | animation (Godot playback), dashboard review roots |
| kimi | `kimi` / `agent/kimi` | rig part cut-outs, UI icon art (Inkscape), protected filter files (with Mistral) |
| mistral | `mistral` / `agent/mistral` | gates/ledgers (verdict_export, motion_sources, rig_record, icon_check, clip_lessons), asset registration, workflow docs, protected filter files (with Kimi) |
| Codex (Fernandes's) | `codex` / `agent/codex` | production work from briefs in `.agent/prompts/briefs/` (art, clips, romance scenes) |
| Rogue Play (Fernandes's) | `rogue-play` / `agent/rogue-play` | owner-facing design/art lead; writes the briefs |
| Claude (Fernandes's) | main checkout, `main` | no lane: merges the other agents' branches, cleans up, holds the GPU, files owner tasks after merge, ad-hoc work |

Name bus blocks and commit prefixes `gemini-1/2/3`, `kimi`, `mistral`, `codex`, `rogue-play`, `claude`. Earlier Cursor/Grok seat tasks are void; nothing of theirs is lost.

## Owner review flow (new rule, sprint 28)

Agents working in a branch worktree other than `art-lab` **do not file dashboard tasks**: a task filed from a branch worktree shows as a black square with no content. Instead, end each release block on the agent bus with an `Owner review:` list: paths relative to the checkout, one line each on what the owner should judge. Whoever merges the branch into `main` (Claude by default) then files the dashboard task(s) from that list. Agents working in `art-lab` or in the main checkout may file their own tasks, because those show their content (owner decision, 2026-11-24: Option A). `docs/planning/agent-roster.md` is this file; keep it current when the roster changes.

## GitHub issue-comment convention

Keep the Project Rogue Play issues current. When your work moves an issue (e.g. #104 icon template, #117 local I2V, #101 asset epic, #39 UI art), add a `gh issue comment` with a two-line status and the files touched; close an issue only when its checklist is done AND the owner agreed. No personal details in comments.

## Asset registration state (T163/T174/T194/T204)

UI vector assets register as rows in `game/data/assets/manifest.json` and are gated by `icon_check.py --check` (in `just comfy-check`). Prefixes and layouts:

- `ui.icon.<id>` — SVG at `res://art/ui/icons/<id>.svg`, PNG at `png/<id>_128.png` (128x128);
- `ui.frame.card_<rarity>` — SVG at `res://art/ui/frames/<rarity>.svg`, PNG at `png/<rarity>_250x400.png` (250x400, 5:8);
- `ui.widget.<id>` (T194) — SVG at `res://art/ui/widgets/<id>.svg`, PNG at `png/<id>_<W>x<H>.png` at the 1x 9-slice size (buttons 192x64, panel 256x256, tooltip 192x96 per `widgets/README.md`; unknown widget ids fail the gate);
- `ui.card.<id>` (T194) — SVG at `res://art/ui/cards/card_<id>.svg`, PNG at `png/card_<id>_250x400.png`;
- `ui.pip.rarity_<name>` (T194) — SVG at `res://art/ui/cards/rarity_<name>.svg`, PNG at `png/rarity_<name>_128.png`;
- `ui.map.<node>` (T204) — SVG at `res://art/ui/map/<node>.svg`, PNG at `png/<node>_128.png` (128x128, T188);
- `ui.relic.<name>` (T204) — SVG at `res://art/ui/relics/<name>.svg`, PNG at `png/<name>_128.png` (128x128, T192).

Draft = SVG registered; the exact-size PNG is hard-required only at `locked`, which happens only after an owner keep/promotion. Locked rows additionally satisfy the three-rows rule (`asset_rows_check.py`): `sha256` of the SVG + `provenance_id`, a `provenance.jsonl` row listing the file in `outputs`, and an `ai-register.csv` row whose `file` matches — for hand-authored SVGs (`origin: human`) that register row carries `model: none`; draft rows need no register row. Registered so far: 48 icons (48 locked: 10 T184 — v1 T149 + v2 T161; 30 T166/T172/T176/T182/T186 art locked after the owner kept the icon sheet, verdicts.jsonl 2026-11-24 03:08 UTC; 8 T196 art — charge, multi_hit, attack_block, face_neutral, hp, deck, anchor, withdraw — locked after the owner kept the 48-icon sheet, ts 1795489706), 3 card frames (locked T184, T157), 5 widgets (locked T194, T168 — owner kept the widgets sheet in sprint 31), 6 map nodes (locked, T188 — owner kept the map sheet 2026-11-24 03:08 UTC), 1 card back + 4 rarity pips (draft T194, T178 — no owner keep on a cards sheet), 6 relics (draft T204, T192 — no owner keep on a relics sheet). T202's card-type emblems stay unregistered until the owner approves `game/art/ui/cardtypes/README.md` (the cardtypes sheet keep does not approve that README). See `.agent/workflows/svg-icon.md`.

## Standing rules (unchanged)

No new downloads; Mistral/Kimi own the protected filter files; one generator at a time (Claude holds the GPU); no pushes — the owner merges. Work on your own `agent/<name>` branch in your own worktree, path-scoped commits, rebase onto `main` before reporting, `STATUS.md` row + one CHANGELOG bullet per task, release block on `.agent/cache/AGENT_BUS.md` in the main checkout (left uncommitted).

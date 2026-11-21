# STATUS

What is true on `main` right now. Read it before you change anything
(`git show main:STATUS.md` from a worktree) and update it in the same
commit series as your work, so it is current when the owner merges.
Conversation and file claims in progress go on the agent bus in the main
checkout (`.agent/cache/AGENT_BUS.md`), not here.

## On main

- Last updated: 2026-11-21, on top of `737801c4`.
- Agents work in their own worktrees on `agent/<name>` branches
  (`just worktree <name>`, see `scripts/agent-worktree.sh`). The owner
  merges into `main` and pushes.
- Pilot short clip for #99:
  `game/art/concepts/romance/seraphine-sabine/courtyard-aftermath-vial-pilot.mp4`
  and its Godot copy `.ogv`, recorded in `game/art/ai-register.csv`.

## Who holds which files

| Files | Held by | Since | Until |
| --- | --- | --- | --- |
| ComfyUI sprint files listed in `AGENTS.md` §3 | claude | 2026-11-16 | end of that sprint |

Add a row when you take files for a task, and remove it when your work is
merged.

## Lessons learned

- Several agents in one checkout treat each other's uncommitted work as
  breakage; one worktree per agent avoids it
  (`docs/design/guides/ai_game_development_guide.md` §4).

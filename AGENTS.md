# AGENTS.md

The one instructions file for AI coding agents working in this repository.
`CLAUDE.md`, `GEMINI.md`, `pipeline/AGENTS.md` and
`.cursor/rules/protected-filter-files.mdc` only point here. If another file in
the repo seems to set a rule for agents, this file wins.

The rule set is kept deliberately small. Everything else in `docs/` is
guidance, not rules.

## 1. Protected filter files

- `config/banned_tags.txt`: the deny list. It is the only place the banned
  terms are written down. Don't copy, quote or restate them anywhere else.
- `pipeline/src/filter/banned_tags.py`
- `pipeline/tests/test_banned_tags.py`
- `tools/ci/banned_tags_owners.py`

**Who may change them:** Kimi, Mistral and Rogue Play, each only with the
owner's explicit approval for that change. Claude, Gemini and Cursor agents
never create, edit, move, rename, reformat or delete these files. Any other
agent needs the owner's explicit approval first.

**If you think a change is needed:** don't make it. Post the proposed change
and your reasoning on the agent bus (`.agent/cache/AGENT_BUS.md`) and ask the
owner. Wait for the owner's approval.

The pre-commit hook (`tools/ci/banned_tags_owners.py`) and
`.github/CODEOWNERS` cover the same files and the same authors.

## 2. No self-made rules, no interference

- Don't invent, add or enforce repo rules of your own: not in code, config,
  docs, the agent bus or commit messages. New rules come only from the owner
  and live in this file or in the filter code under `pipeline/src/filter/`.
- Don't stop, kill, block, revert or otherwise interfere with another agent's
  processes or work. If you think another agent's task is wrong, say so on the
  agent bus and let the owner decide.
- Don't attribute a decision to the owner unless the owner made it.

## 3. Pointers

- Architecture: `docs/ARCHITECTURE.md`
- Development setup and workflow: `docs/DEVELOPMENT.md`, `git/CONTRIBUTING.md`
- Testing: `docs/TESTING.md`
- Content tiers (T0/T1/T2): `docs/design/game_design_document.md` §4
- Coordination between agents: `.agent/cache/AGENT_BUS.md`

The history behind the protected-files rule is in this file's git history.

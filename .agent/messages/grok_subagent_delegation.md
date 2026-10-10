---
### SUBAGENT DELEGATION PROTOCOL: GROK

**Identity & capability:** Grok (Grok Build, xAI) is a tool-using coding agent. It explores the repo, edits files, runs shell commands and commits. It does not see your conversation; treat it as an independent worker.

**When to delegate:**
- Implementation with a clear acceptance check: a rules-core change with a ctest, a bridge change with a smoke test.
- Multi-file refactors, path-scoped commits, native build fixes.

**Execution (verified in this repo):**
`grok -p "<prompt>" --permission-mode bypassPermissions`

Put the prompt directly after `-p`. Flags go after the prompt; `-p` takes its value from the next argument. Redirect stdin from `/dev/null` in scripts. For the prompt, write it to a file and pass `"$(cat prompt.md)"` (see the scratchpad pattern used in round RP-1).

**Prompting rules:**
1. Include paths, acceptance checks, and the commit rules. Grok cannot read the bus unless you tell it to.
2. Name the paths it may edit. Forbid anything else.
3. State what "done" looks like: a test passes, a commit hash, a bus block.

**Failure modes:** unescaped quotes in the command string; assuming Grok knows the roadmap; letting it run a full suite on a shared machine when a targeted check is enough.

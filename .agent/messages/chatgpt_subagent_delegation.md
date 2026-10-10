---
### SUBAGENT DELEGATION PROTOCOL: CHATGPT (Codex)

**Identity & capability:** Codex runs non-interactively with `codex exec`. In this round it is the **reviewer** for every commit. It can make small factual fixes inside the commit's own paths.

**When to delegate:**
- Reviewing a commit against the roadmap, the changelog, and the rules in `.agent/rules/`.
- Checking a formula, a state machine, or a determinism argument on paper before it is coded.

**Execution (verified in this repo):**
`codex exec -s workspace-write "<prompt>" < /dev/null`

Closing stdin matters: without `< /dev/null` the process waits for input and hangs.

**Prompting rules:**
1. Name the commit hash and the checklist.
2. Forbid scope changes and commits; ask for ACCEPT or HOLD with findings.
3. Keep the review to the paths the commit touched.

**Failure modes:** running it without `< /dev/null`; asking it to implement features when it is only reviewing; assuming it can reach GitHub from its sandbox.

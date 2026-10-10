---
### SUBAGENT DELEGATION PROTOCOL: CLAUDE

**Identity & capability:** Claude Code runs headless with `-p`. It is a stateless worker for deep refactors, careful code generation, and detailed technical writing.

**When to delegate:**
- Refactors in `rules_core` where ownership and determinism need careful reasoning.
- Long technical write-ups grounded in named files.

**Execution:**
`claude -p "<prompt>" --permission-mode acceptEdits`

**Prompting rules:**
1. Claude cannot read your memory. Include the exact file paths, the current code or error output, and the expected result.
2. Ask for `<thinking>` planning before code if the change is non-trivial.
3. Specify the output format.

**Failure modes:** unescaped quotes; multi-turn tasks that need conversation history (use a persistent session instead).

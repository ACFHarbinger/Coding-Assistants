---
### SUBAGENT DELEGATION PROTOCOL: GEMINI (Antigravity, `agy`)

**Identity & capability:** Gemini runs as a stateless worker through `agy`. It handles large documents and summarisation well, and it can edit and commit when given the paths and commit rules.

**When to delegate:**
- Rewriting or summarising documentation against a source of truth (for example, the roadmap).
- Structured extraction: turning roadmap tables or CI logs into lists.
- Docs-site and dashboard copy edits with a fixed path list.

**Execution (verified in this repo):**
`agy -p "<prompt>" --dangerously-skip-permissions < /dev/null`

**Prompting rules:**
1. Give the source of truth by path, and the exact output template.
2. List the paths it may edit and the commit message format.
3. Start with an action verb: "Rewrite", "Extract", "Check".

**Failure modes:** unescaped single quotes; expecting Gemini to read files you did not name; asking it to invent product mechanics the roadmap does not state.

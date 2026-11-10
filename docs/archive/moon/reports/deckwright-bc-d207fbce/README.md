# Deckwright atlas (cloud agent bc-d207fbce)

Provenance for the files in this folder. The files next to this README are the agent's
originals and have not been edited.

| | |
|---|---|
| Agent | `bc-d207fbce-642f-48bf-a225-f3ad365bc59b`, "AI game development plan" |
| Output | "Deckwright", a production atlas: a multi-page Next.js 16 site with an avenue explorer |
| Draft commits | `0457325` "Add Deckwright, a production atlas for a small-team deckbuilder.", then `495ac2f` "Allow the dev server to hydrate at 127.0.0.1." |
| Shared draft | Agent `bc-803d1a63` (the research dossier) rebased onto `495ac2f` in the same draft (`72ef923`) and merged `README.md` |
| Collected | 10 October 2026, rebuilt from the agent's transcript |

## Files

- `FINAL_REPORT.md`: the agent's final report, verbatim.
- `REPO_README.md`: the `README.md` this agent committed. This is its own version, not the merged
  README that `bc-803d1a63` pushed later.

## Where the rest went

The atlas content (pages, avenue explorer, source ledger) is site code. It is in
`docs/dashboard/src/agents/deck/` and runs inside the merged dashboard (`docs/dashboard/index.html`,
routes `#/deckwright/...`). Not carried over: `tmp-scaffold/AGENTS.md`, which is the stock
create-next-app agent note left over from scaffolding and not part of the plan.

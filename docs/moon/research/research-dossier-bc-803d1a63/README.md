# Research dossier (cloud agent bc-803d1a63)

Provenance for the files in this folder. The files next to this README are the agent's
originals and have not been edited.

| | |
|---|---|
| Agent | `bc-803d1a63-9781-41e0-85d0-aa75d226c30b`, "AI game development plan" |
| Output | A nine-part, source-backed research dossier with a gated roadmap, budgets and a risk register |
| Draft commit | `72ef923`, pushed to `main` after rebasing onto `495ac2f` from the Deckwright agent (`bc-d207fbce`) |
| Collected | 10 October 2026, rebuilt from the agent's transcript |

It sits in `research/`, not `reports/`, because the agent framed it as the research companion
to the Deckwright atlas ("the long-form, source-backed write-up").

## Files

- `docs/00-executive-summary.md` … `docs/08-sources.md`: the dossier, verbatim.
- `FINAL_REPORT.md`: the agent's final report, verbatim.
- `REPO_README.md`: the agent's last `README.md`, the version merged during its rebase. It
  opens with the Deckwright atlas description and run instructions. That site is
  `bc-d207fbce`'s work, and it is in `docs/dashboard` (routes `#/deckwright/...`).

The merged dashboard renders these documents (routes `#/docs/dossier/...`). It imports them
from this folder at build time.

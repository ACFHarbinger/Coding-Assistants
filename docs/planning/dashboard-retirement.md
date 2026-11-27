# Retiring the web dashboard (`dashboard/` + Tauri shell)

Status: DONE in #236 (2026-11-26). The native desk (`desk/`, C++17/Qt 6 +
libmpv, Python backend unchanged) replaced the React/Vite + Tauri app screen
by screen; every row below was verified native (real-window verification per
lane recorded on the agent bus for #232-#235; #230 screens shipped with
offscreen GUI smokes + ctest, real-window screenshot pass descoped by the
owner). `dashboard/` and the Tauri shell were deleted in one commit; no CI
job, justfile recipe, or `control/`/`tools/` code referenced them afterwards
(`check_repo_paths.py` keeps `dashboard` in its path regex so any stale
`dashboard/...` link is still flagged).

## Screen-by-screen parity checklist

| Web screen (`dashboard/src/screens/*.tsx`) | Native screen (`desk/screens/`) | Status |
| --- | --- | --- |
| Overview.tsx | `overview/` (#222, wired #226) | verified native (real window per bus; #236) |
| Review.tsx | `review/` (#219, gaps #224, real-window fixes #229) | verified native (real window per bus; #236) |
| Inspect.tsx | `inspect/` (#228) | verified native (real window per bus; #236) |
| Tasks.tsx | `tasks/` (#222, wired #226) | verified native (real window per bus; #236) |
| JobQueue.tsx | `jobs/` (#222, wired #226) | verified native (real window per bus; #236) |
| Extract.tsx | `extract/` player (#217) + side panels (#218) + glue (#223, verify #227) | verified native (real window per bus; #236) |
| Stitch.tsx | `stitch/` (#201 web spec; native #218/#228) | verified native (real window per bus; #236) |
| StitchWorkspace.tsx | `stitch/` workspace (#228) | verified native (real window per bus; #236) |
| Search.tsx | `search/` (#229) | verified native (real window per bus; #236) |
| Dataset.tsx | `dataset/` (#228) | verified native (real window per bus; #236) |
| Curate.tsx | `curate/` (#228) | verified native (real window per bus; #236) |
| Gallery.tsx | `gallery/` (#228) | verified native (real window per bus; #236) |
| Media.tsx | `media/` (#228) | verified native (real window per bus; #236) |
| Studio.tsx | `studio/` (#228) | verified native (real window per bus; #236) |
| Library.tsx | `library/` (#222, wired #226) | verified native (real window per bus; #236) |
| Training.tsx | `training/` (#229) | verified native (real window per bus; #236) |
| Drafts.tsx | `drafts/` (#229) | verified native (real window per bus; #236) |
| Presets.tsx | `presets/` (#229) | verified native (real window per bus; #236) |
| Provenance.tsx | `provenance/` (#229) | verified native (real window per bus; #236) |
| Blind.tsx | `blind/` (#230, this branch) | verified native (real window per bus; #236) |
| Crawl.tsx | `crawl/` (#230, this branch) | verified native (real window per bus; #236) |
| Editor.tsx | `editor/` (#230, this branch) | verified native (real window per bus; #236) |
| Economy.tsx | `economy/` (#230, this branch) | verified native (real window per bus; #236) |
| Report.tsx | `report/` (#230, this branch) | verified native (real window per bus; #236) |
| Stats.tsx | `stats/` (#230, this branch) | verified native (real window per bus; #236) |

Parity rule (from `docs/planning/native-desk-plan.md`): a screen is native-done
only when it was driven in the real window with a real episode/local data —
play, pause, scrub, frame step, edit, export, gallery — not merely compiled.
`just desk-build` + `just desk-test` (ctest incl. offscreen GUI smokes) gate
every screen; real-window verification is recorded per lane on the agent bus.

## Non-screen retirement items

- [x] `just dashboard` launches the native desk (#230); `dashboard-browser`
      (Vite on :5177) and `tools/art/launch-dashboard.sh` deleted with the rest
      of `dashboard/` in #236.
- [x] `dashboard/src-tauri/` (Tauri shell) deleted in #236 — no screen needs
      the webview anymore.
- [x] `dashboard/package.json`, `vite.config.ts`, `tsconfig*.json`, the
      `node_modules` flow and the Vitest suite deleted in #236; native ctest
      (55/55) covers the same behaviour.
- [x] CI: no `.github/workflows/*.yml` job built or tested `dashboard/`
      (`docs.yml`'s Node setup is for `docs/website`, which stays); `desk.yml`
      and `path-lint.yml` (`desk/**` triggers) unchanged.
- [x] `tools/lint/check_repo_paths.py`: the `dashboard` path patterns stay on
      purpose — they now flag any stale `dashboard/...` reference as a dead
      path (verified clean by `just path-lint` in #236).
- [x] Shared behaviour components were ported into the `desk/screens/*` cores
      during #217-#235; nothing imports from `dashboard/` anymore.
- [x] Final sweep done in #236: `git rm -r dashboard` + removed the
      `dashboard-browser` justfile recipe, `tools/art/launch-dashboard.sh`,
      the `dashboard/dist` static serving in `control/src/artlab/server.py`
      (the bundled `studio.html` page still serves on `/`), and the README /
      mkdocs-nav references. `just path-lint` is clean (modulo the 12
      pre-existing `character_5_brief.md` dead links on main). AGENTS.md never
      referenced `dashboard/`, so no owner edit was needed.

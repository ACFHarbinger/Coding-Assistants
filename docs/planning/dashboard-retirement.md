# Retiring the web dashboard (`dashboard/` + Tauri shell)

Status: working checklist for #230. The native desk (`desk/`, C++17/Qt 6 +
libmpv, Python backend unchanged) replaces the React/Vite + Tauri app screen
by screen. `dashboard/` is frozen: no new features there; it is only a
behaviour reference while porting. Delete `dashboard/` (and
`dashboard/src-tauri/`, the Vite config and CI jobs that build it) only when
every row below is checked.

## Screen-by-screen parity checklist

| Web screen (`dashboard/src/screens/*.tsx`) | Native screen (`desk/screens/`) | Status |
| --- | --- | --- |
| Overview.tsx | `overview/` (#222, wired #226) | in flight round 3 |
| Review.tsx | `review/` (#219, gaps #224, real-window fixes #229) | in flight round 3 |
| Inspect.tsx | `inspect/` (#228) | in flight round 3 |
| Tasks.tsx | `tasks/` (#222, wired #226) | in flight round 3 |
| JobQueue.tsx | `jobs/` (#222, wired #226) | in flight round 3 |
| Extract.tsx | `extract/` player (#217) + side panels (#218) + glue (#223, verify #227) | in flight round 3 |
| Stitch.tsx | `stitch/` (#201 web spec; native #218/#228) | in flight round 3 |
| StitchWorkspace.tsx | `stitch/` workspace (#228) | in flight round 3 |
| Search.tsx | `search/` (#229) | in flight round 3 |
| Dataset.tsx | `dataset/` (#228) | in flight round 3 |
| Curate.tsx | `curate/` (#228) | in flight round 3 |
| Gallery.tsx | `gallery/` (#228) | in flight round 3 |
| Media.tsx | `media/` (#228) | in flight round 3 |
| Studio.tsx | `studio/` (#228) | in flight round 3 |
| Library.tsx | `library/` (#222, wired #226) | in flight round 3 |
| Training.tsx | `training/` (#229) | in flight round 3 |
| Drafts.tsx | `drafts/` (#229) | in flight round 3 |
| Presets.tsx | `presets/` (#229) | in flight round 3 |
| Provenance.tsx | `provenance/` (#229) | in flight round 3 |
| Blind.tsx | `blind/` (#230, this branch) | this branch |
| Crawl.tsx | `crawl/` (#230, this branch) | this branch |
| Editor.tsx | `editor/` (#230, this branch) | this branch |
| Economy.tsx | `economy/` (#230, this branch) | this branch |
| Report.tsx | `report/` (#230, this branch) | this branch |
| Stats.tsx | `stats/` (#230, this branch) | this branch |

Parity rule (from `docs/planning/native-desk-plan.md`): a screen is native-done
only when it was driven in the real window with a real episode/local data —
play, pause, scrub, frame step, edit, export, gallery — not merely compiled.
`just desk-build` + `just desk-test` (ctest incl. offscreen GUI smokes) gate
every screen; real-window verification is recorded per lane on the agent bus.

## Non-screen retirement items

- [ ] `just dashboard` now launches the native desk (#230); `dashboard-browser`
      (Vite on :5177) and `tools/art/launch-dashboard.sh` stay until every screen
      above is native, then get deleted.
- [ ] Delete `dashboard/src-tauri/` (Tauri shell) once no screen needs the webview.
- [ ] Delete `dashboard/package.json`, `vite.config.ts`, `tsconfig*.json`,
      `node_modules` flow, and the dashboard Vitest suite — after native ctest
      covers the same behaviour.
- [ ] CI: remove/adjust any `.github/workflows/*.yml` job that builds or tests
      `dashboard/` (check `docs.yml`, `path-lint.yml` path filters, and any
      dashboard test job); keep `desk.yml`.
- [ ] `tools/lint/check_repo_paths.py`: drop `dashboard.tests`-style stale-path
      allowances only after `dashboard/` is gone.
- [ ] Shared behaviour components (`dashboard/src/components/QueryBuilder.tsx`
      etc.) are ported into the relevant `desk/screens/*` cores; nothing imports
      from `dashboard/` anymore.
- [ ] Final sweep: `git rm -r dashboard` and update README/AGENTS references
      (AGENTS.md only via the owner), then `just path-lint` must be clean.

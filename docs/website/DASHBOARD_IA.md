# Dashboard Information Architecture & Wireframes

**Status:** ⏸️ On hold — all views are placeholders (RP-2D)
**Source of truth:** [`docs/moon/ROADMAP.md`](../../moon/ROADMAP.md) v1.3 (Rogue Play month-one roadmap)

---

## 1 — Current state

Rogue Play has **no game data yet**: no runs, no CI batches, no combat telemetry, no playtest
sessions. The month-one prototype sprint (starting 12 Oct 2026) builds the rules core and two
prototypes, P-A "Allure meter" and P-B "stance-weaving duelist", gated by G1–G4. Real dashboard
content arrives only after those prototypes play digitally (target: gate G3, week of 26 Oct
2026, for run-shaped data; gate G4, week of 2 Nov 2026, for playtest data).

Until then, every dashboard route renders the shared
[`PlaceholderView`](src/frameworks/react/views/PlaceholderView.tsx):

> TBD (owner) — no Rogue Play data yet; month-one prototype in progress.

The routes stay registered in [`src/router.tsx`](src/router.tsx) so navigation and the Cypress
specs remain valid.

## 2 — Route & Navigation Structure

```
/                           → HomeView (Rogue Play product home)
/docs                       → DocPage
/dashboard                  → DashboardView (placeholder)
  /dashboard/runs           → RunHistoryView (placeholder)
  /dashboard/ci             → CiStatusView (placeholder)
  /dashboard/playtest       → PlaytestNotesView (placeholder)
  /dashboard/lore-map       → LoreMapView (placeholder)
  /dashboard/visualizer     → UnitVisualizerView (placeholder, "Card Visualizer")
  /dashboard/requirements   → DashboardRequirementsView (placeholder)
```

**Topbar:** "Dashboard" link in `App.tsx` points at `/dashboard`.

## 3 — Data files

The committed JSON files under `public/dashboard-data/` are empty placeholders (valid JSON, one
`_note` field plus an empty array) so the shape of the future data is visible without inventing
content:

| File | Placeholder content | Expected real data |
| --- | --- | --- |
| `run_history.json` | `{ "_note", "runs": [] }` | Seeded `rp_sim` / prototype runs after G3 |
| `ci_status.json` | `{ "_note", "workflows": [] }` | `game/` CI results once the job is re-targeted (G1) |
| `playtest_sessions.json` | `{ "_note", "sessions": [] }` | Playtest rounds from week 4 (G4) |

## 4 — Design principles (carried over, to apply when views are built)

1. **Static-first.** Read committed JSON batch files — no live API calls until a backend exists.
2. **React host, native component.** Dashboard views are standard React routes, not foreign-root
   islands.
3. **Same design tokens.** Reuse `.panel`, `.glass`, CSS custom properties (`--accent-gold`,
   `--text-muted`, etc.) from `src/styles/`.
4. **Sidebar on `/dashboard/*` routes.** The dashboard is a documentation-adjacent surface.
5. **Progressive disclosure.** Lead with the gate-status summary; detail one click deeper.

## 5 — Wireframes

Deferred — TBD (owner) once the month-one gates define which metrics actually matter. The gate
criteria in `docs/moon/ROADMAP.md` §4 are the starting point (G2 throughput/determinism, G3
telemetry + EXP-001, G4 playtest scoring), not a dashboard spec.

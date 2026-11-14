# Project Rogue Play: merged plan dashboard

One static page that brings together everything the four "AI game development plan" cloud
agents produced (10 October 2026). It has the two interactive sites, the two long-form plans,
and two merged views that compare them.

## Open it

Open `index.html` in any browser, from disk or from any static server. No build, network, or
server is needed. Scripts, styles, fonts, and all four agents' content are inlined (about 1 MB).
Every view has a deep link, for example `index.html#/deckwright/avenues` or `index.html#/field#money`.

## Sources

| Agent | Name | What it built | Lives in |
|---|---|---|---|
| `bc-543cf4c6` | Field plan | Interactive brief (Next.js 15) | `src/agents/field/`, route `#/field` |
| `bc-d207fbce` | Deckwright atlas | Multi-page atlas with avenue explorer (Next.js 16) | `src/agents/deck/`, routes `#/deckwright/...` |
| `bc-d60925d3` | Written plan | Nine-part plan | `docs/archive/moon/reports/written-plan-bc-d60925d3/`, routes `#/docs/plan/...` |
| `bc-803d1a63` | Research dossier | Nine-part research dossier | `docs/archive/moon/research/research-dossier-bc-803d1a63/`, routes `#/docs/dossier/...` |

The written plan and the dossier are imported from their `docs/moon` folders at build time,
so there is one copy of each document.

## Features and where they come from

| Feature | Origin | Route |
|---|---|---|
| Merged shell: grouped sidebar, `/` filter, narrow-screen drawer, hash deep links, in-page anchors, palette switch (Original / Night / Paper) | Merge | `#/overview` |
| Overview: the four recommendations side by side, agreements, feature map | Merge (content from all four) | `#/overview` |
| Where the plans differ: decision table and number checks with each plan's wording | Merge (content from all four) | `#/compare` |
| Hero with headline stats (22×, 67%, 57%) and the six defaults | Field plan | `#/field#thesis` |
| Market: stat tiles, supply and attention bar charts, comps | Field plan | `#/field#market` |
| Five-avenue switcher (fit, money, content, trade-offs, steps) | Field plan | `#/field#avenues` |
| Storefront table for adult content (9 routes) and the one-sim-two-builds rules | Field plan | `#/field#distribution` |
| Engine picker by priority plus tabbed comparison of four engines | Field plan | `#/field#stack` |
| Systems: player-facing vs lab uses of optimization, repo layout, what to leave out | Field plan | `#/field#systems` |
| Art lab: four-level artist/agent ladder, twelve-month practice plan | Field plan | `#/field#art` |
| Roadmap by team size (1/2/3 people), first month, explicitly later | Field plan | `#/field#roadmap` |
| Money model: Quiet / Noticed / Hit presets and eight sliders (copies, price, realization, store cut, team, months, cosmetic attach and price) → illustrative net and per-person monthly | Field plan | `#/field#money` |
| Risk cards and source accordions | Field plan | `#/field#sources` |
| Atlas home: recommended path and three fixed rules | Deckwright | `#/deckwright` |
| Market page with comps and the yield scratch pad (copies × price slider, after-cut gross) | Deckwright | `#/deckwright/market` |
| Avenue explorer: seven constraints → engine, stores, scope, warnings, first 90 days | Deckwright | `#/deckwright/avenues` |
| Craft: 24-week apprenticeship and the Krita / ComfyUI / Blender workflow ladder | Deckwright | `#/deckwright/craft` |
| Systems page: balance foundry and the forecast combat puzzle | Deckwright | `#/deckwright/systems` |
| Roadmap of exit tests, risks page | Deckwright | `#/deckwright/roadmap` |
| Source ledger with Official / Estimate / Policy / Secondary tags and inline citation links | Deckwright | `#/deckwright/sources` |
| Written plan reader: nine documents plus README, cross-links kept, heading anchors | Written plan (reader added by the merge) | `#/docs/plan/00-executive-summary` |
| Research dossier reader: nine documents plus README | Research dossier (reader added by the merge) | `#/docs/dossier/00-executive-summary` |

## What the merge changed and what it kept

- **Agent code is unchanged.** `src/agents/field` and `src/agents/deck` are the agents' `app/`,
  `components/` and `lib/` files, byte for byte. The exceptions:
  - Both Next.js `layout.tsx` / `globals.css` files are left out. The shell (`src/App.tsx`,
    `src/styles.css`) takes over their job: fonts, theme tokens, and page frame.
  - Some shadcn/ui primitives were installed by the agents' `shadcn add` commands, so the
    transcripts never captured them. They were re-added from the same registry style each
    agent used: `radix-nova` for the Field plan (`badge`, `separator`) and `base-nova` for
    Deckwright (`badge`, `card`, `label`, `select`, `separator`, `slider`, `table`, `toggle`,
    `toggle-group`).
- **Next.js runtime shims** (`src/shims/`): `next/link` and `next/navigation` become hash routes,
  so Deckwright's internal links and active-tab header work inside one file.
- **Palettes**: *Original* keeps each agent's own theme (Field dark, Deckwright paper). *Night* and
  *Paper* put both sites on one theme. A few Field colours that are hard-coded for its dark theme
  get paper-safe overrides under *Paper*. The choice is saved in `localStorage`.

## Rebuild

```bash
cd docs/dashboard
npm install
npm run build      # writes index.html
npm run typecheck  # shell, Field and Deckwright type-checked separately
```

`build.mjs` runs the Tailwind v4 CLI over the shell and both agents' sources, then bundles
`src/main.tsx` with esbuild. An alias plugin resolves each agent's `@/...` imports to its own
folder. Finally it inlines the JS, CSS, and woff2 fonts into `index.html`. `node_modules/` and
`dist/` are git-ignored.

## Verified

Headless Chrome at 1280×800 and 390×844: every route renders with no console errors, no
network requests, and no horizontal overflow. The interactive controls were exercised in both
sizes: avenue and engine switches, art levels, team-size roadmap, money sliders, accordions,
the avenue explorer and its presets, the yield slider, citation links, the doc cross-links,
the compare filter, the `/` filter, the palette switch, and the narrow-screen drawer.

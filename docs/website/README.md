# docs/website/

Vite + React 19 + TypeScript documentation portal and product home for **Project Rogue Play** —
an anime roguelike deckbuilder (desktop/Steam first). Deployed to GitHub Pages from the `gh-pages`
branch by [`.github/workflows/docs.yml`](../../.github/workflows/docs.yml).

This package lives at `docs/website/` (not a nested `react/` subfolder). Shared modules (`styles/`,
`hooks/`, `utils/`, etc.) sit under `src/`; React host UI (`components/`, `views/`) and the shell
live under `src/frameworks/react/`.

## What the site is

A single SPA that combines:

1. **Product home** (`/`) — the Rogue Play landing page: what the game is, the month-one
   prototype sprint (P-A "Allure meter", P-B "stance-weaving duelist"), gates G1–G4, the stack,
   and the content model in [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md) §3 (owner, 2026-11-12: explicit content is in the Steam/PC base game). The landing copy in `src/frameworks/react/views/HomeView.tsx` still states the older DLC split and was not changed in this docs pass. Rendered by
   `src/frameworks/react/views/HomeView.tsx`.
2. **Documentation portal** (`/docs/...` and other nav routes) — every page in
   [`docs/mkdocs.yml`](../mkdocs.yml)'s `nav:` tree, plus a curated list of repo-wide guides
   outside `docs/`, rendered from Markdown at build time.
3. **Developer dashboard** (`/dashboard/...`) — routes for run history, CI status, playtest
   notes, and requirements. **All of them are placeholders right now**: Rogue Play has no game
   data yet (month-one prototypes in progress), so each route renders the shared
   `PlaceholderView` ("TBD (owner) — no Rogue Play data yet") until real telemetry lands.

### Running it locally

```bash
# from the repository root
npm install
npm run dev          # or: npm run site:dev
# http://localhost:5173
```

Or from this package:

```bash
cd docs/website
npm install
npm run dev
```

### Navigating the site

- The **topbar** switches between the product home (logo/brand), the documentation portal
  (**Documentation**), and the dashboard (**Dashboard**).
- The **sidebar** groups sections from `mkdocs.yml` + `scripts/generate-nav.mjs` `EXTRA_SECTIONS`.
- **⌘K / Ctrl+K** fuzzy-searches page titles and source paths.
- Doc pages include an **"On this page"** TOC, **prev/next** links, and **Edit on GitHub**.
- **☀️/🌙** theme toggle (persisted in `localStorage`, Redux-owned — see `src/libraries/redux/`).

### Adding content

- **New docs page:** add the Markdown under `docs/` and list it in [`docs/mkdocs.yml`](../mkdocs.yml)
  `nav:`. Run `npm run site:nav` (or any `dev`/`build`) to regenerate the nav.
- **Repo-wide guide outside `docs/`:** add `{ title, source }` under `EXTRA_SECTIONS` in
  [`scripts/generate-nav.mjs`](scripts/generate-nav.mjs).
- **Dashboard data:** the JSON files under `public/dashboard-data/` are committed placeholders
  (`_note` + empty arrays). Replace them with real Rogue Play data once the prototypes play
  digitally, then rebuild the corresponding view on top of `PlaceholderView`.

## How the app is built

| Path | Role |
| --- | --- |
| `index.html` | Entry HTML + GitHub Pages SPA redirect restore script |
| `public/404.html` | SPA fallback for deep links on GitHub Pages |
| `vite.config.ts` | `SITE_BASE`, React plugin, `server.fs.allow` for repo-root Markdown |
| `postcss.config.js` | Tailwind + Autoprefixer |
| `tailwind.config.js` | Content globs for React; dark mode via `[data-theme="dark"]`; preflight deliberately left on the default (see `src/styles/tailwind.css`) |
| `scripts/generate-nav.mjs` | Builds `src/nav.generated.ts` from `mkdocs.yml` + extras |
| `astro.config.mjs` | Astro month-one status page → `public/astro-island/` |
| `.storybook/` | Storybook (`@storybook/react-vite`) → `public/storybook/` (`stories/ThemeToggle.stories.tsx`) |
| `typedoc.json` | TypeDoc markdown for `src/utils/format.ts` (`npm run docs:api`; `api/` is gitignored) |
| `src/main.tsx` | App bootstrap (Redux provider, router provider, Tailwind/theme CSS) |
| `src/router.tsx` | Routes: `/` home, `/dashboard/*` placeholders, catch-all docs |
| `src/styles/` | Tailwind entry, theme, markdown, hub CSS |
| `src/hooks/` | Docs loading, Markdown pipeline, theme (Redux-backed), click-outside/focus/intersect, reduced-motion |
| `src/utils/` | Shared helpers (`baseUrl`, `format`) |
| `src/frameworks/react/App.tsx` | Shell layout wrapper (topbar / sidebar) |
| `src/frameworks/react/views/` | `HomeView` (product home), `DocPage` (Markdown portal), `PlaceholderView` + seven dashboard view stubs |
| `src/frameworks/react/components/` | Shell chrome (Sidebar, SearchBox, ThemeToggle) |
| `src/frameworks/astro/` | Astro island source (`pages/index.astro`) — month-one rules core, prototypes, and gates |
| `src/frameworks/shared/` | Framework-neutral island lifecycle logging |
| `public/astro-island/` | Prebuilt Astro static page (from `npm run build:astro`) |
| `public/storybook/` | Prebuilt Storybook static site (from `npm run build-storybook`) |
| `src/libraries/form/` | TanStack Form (`@tanstack/react-form`) helper |
| `src/libraries/motion/` | Framer Motion variants / re-exports |
| `src/libraries/router/` | React Router factory (`createAppRouter`) |
| `src/libraries/redux/` | Redux store (actions/reducers/state/store) |
| `next.config.js` / `eslint.config.js` | Re-exports from `stack/{next,eslint}/` |

### Build / deploy

```bash
npm run build                 # from repo root workspace
# or
cd docs/website && npm run build

# Astro island only (also runs automatically on prebuild):
npm run build:astro

SITE_BASE=/Project-Rogue-Play/ npm run build   # production subpath
```

Production CI (`.github/workflows/docs.yml`) runs `npm ci && npm run build --workspace
docs/website` and publishes `docs/website/dist/` to `gh-pages`. `prebuild` regenerates the nav,
builds the Astro island into `public/astro-island/`, and builds the Storybook static
site into `public/storybook/` — all before `vite build` runs. The Astro and Storybook steps fall
back to the committed `public/` output if they fail.

### Project layout

```
docs/website/
├── index.html
├── eslint.config.js / next.config.js   # re-export → stack/
├── astro.config.mjs            # Astro island → public/astro-island
├── .storybook/                 # → public/storybook
├── public/
│   ├── astro-island/           # built Astro month-one status page
│   ├── storybook/              # built Storybook site
│   └── dashboard-data/         # placeholder JSON (empty arrays + _note)
├── stack/
│   ├── eslint/, next/
├── vite.config.ts
├── scripts/{generate-nav,check-island-budgets}.mjs
└── src/
    ├── main.tsx
    ├── router.tsx
    ├── nav.generated.ts       # AUTO-GENERATED
    ├── styles/                # tailwind.css entry + theme/markdown/hub CSS
    ├── hooks/
    ├── utils/
    ├── libraries/
    │   ├── form/, motion/, router/, redux/
    └── frameworks/
        ├── react/     (primary — App.tsx, views/, components/)
        │   └── components/
        │       ├── Sidebar.tsx, SearchBox.tsx, ThemeToggle.tsx, …
        ├── astro/     (month-one status island — pages/index.astro)
        └── shared/    (framework-neutral helpers)
```

### Notable implementation notes

- **`nav.generated.ts` is not hand-edited** — regenerated on every `predev` / `prebuild`, and so
  is the sibling `src/docs-content.generated.ts` + `src/docs-content/generated/` (gitignored — see
  `.gitignore`): a static map of one `import()` per navigable doc, keyed by `nav.generated.ts`'s
  `source` strings, that `src/hooks/useDocs.ts` reads. This replaced a Vite-only
  `import.meta.glob()` call, which isn't a real API under webpack and threw a runtime error on the
  `stack/next/` surface — plain, literal `import()` calls code-split identically under both Vite
  and webpack.
- **Theme and search-open state are Redux-owned** (`src/libraries/redux/`) rather than
  component-local — `src/hooks/useTheme.ts` wraps `useAppSelector`/`useAppDispatch`.
- **Dashboard routes are placeholders by design.** Rogue Play has no runs, CI batches, or
  playtest sessions yet; `PlaceholderView` keeps the routes and specs valid until real data
  exists. The committed `public/dashboard-data/*.json` files are empty placeholders.
- **Tailwind's `base` layer (preflight) is deliberately not enabled** — `src/styles/tailwind.css`
  only pulls in `components`/`utilities` so utility classes generate CSS without also flipping on
  a sitewide reset that was never reviewed for visual impact.

## Tooling packages (`stack/`)

| Directory | Role |
| --- | --- |
| [`stack/eslint/`](stack/eslint/) | ESLint flat config; root `eslint.config.js` re-exports it |
| [`stack/next/`](stack/next/) | Alternate Next.js surface over `src/frameworks/react/`; root `next.config.js` re-exports it |

```bash
npm run lint                 # ESLint via stack/eslint/eslint.config.js

npm run next:dev
```

## Tests

Shared harness under [`test/`](test/):

| Path | Role |
| --- | --- |
| `test/unit/` | Components + utils (Vitest + React Testing Library) |
| `test/integration/` | Integration tests + MSW `mocks/` |
| `test/cypress/e2e/` | End-to-end browser flows |
| `test/cypress/integration/` | In-app route checks (history router) |
| `test/cypress/smoke/` | Fast smoke specs |
| `test/cypress/guard/` | Public-copy guard |
| `test/cypress/unit/` | Browser checks (theme toggle) |

```bash
npm test
npm run test:unit
npm run test:integration
npm run dev   # terminal 1
npm run cypress:smoke   # terminal 2
npm run docs:api        # TypeDoc markdown into api/ (gitignored)
```

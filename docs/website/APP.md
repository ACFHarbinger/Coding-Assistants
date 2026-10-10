# Why this site looks the way it does

`docs/website/` is deliberately more than a documentation static-site generator. It serves as
Rogue Play's documentation portal and product home, and keeps the multi-surface architecture
(described below) so future interactive tooling has a place to land.

## Why React as the primary shell

The chrome (topbar, sidebar, search, theme toggle, doc rendering, the product home) is React 19 +
Vite, under `src/frameworks/react/`. This site originally shipped a Vue 3 shell; it was migrated to
React so the whole site consolidates around a single first-class framework instead of splitting
state/behavior between a Vue host and Vue-owned mount points for non-Vue islands. React was the
natural target: `stack/next/` already existed as this site's React meta-framework analogue. State
management moved with it — `src/libraries/redux/` (legacy `createStore`/`combineReducers`, typed
`useAppDispatch`/`useAppSelector`) replaces the former `src/libraries/vuex/`, and the custom Vue
directives (`v-click-outside`, `v-focus`, `v-intersect`) were reimplemented as plain hooks
(`src/hooks/useClickOutside`, `useFocusWhen`, `useIntersect`).

## Why the framework-island scaffolding is (mostly) gone

This site used to embed Aurelia 2, Apollo/GraphQL, and Astro islands plus a React roster board,
each visualizing data of the repo's previous product. That content and its data modules
(`src/simulations/`, `src/stories/`, `src/graphql/`, `src/frameworks/apollo/`,
`src/frameworks/aurelia/`) were removed when the repo pivoted to Rogue Play — an anime roguelike
deckbuilder whose data (cards, runs, telemetry) does not exist yet. What remains:

- `src/frameworks/astro/pages/index.astro` — a minimal placeholder page so `npm run build:astro`
  still produces a valid static site under `public/astro-island/`. TBD (owner) whether Rogue Play
  gets a real island.
- `.storybook/` + the root `stories/` glob — the Storybook surface stays, with no stories until a
  component worth documenting in isolation appears.
- `scripts/check-island-budgets.mjs` — the per-island gzip budget checker stays wired into
  `postbuild` with an empty island list, ready for a future code-split island.
- `src/frameworks/shared/utils.ts` — framework-neutral island lifecycle helpers, kept for the
  same reason.

The dashboard routes (`/dashboard/*`) render a shared `PlaceholderView` for the same reason:
Rogue Play has no run/CI/playtest data yet, so the views are stubs until the month-one prototypes
(see `docs/moon/ROADMAP.md`) produce real telemetry.

## Why MkDocs stays the way it is

`docs/mkdocs.yml` remains the source of truth for the documentation nav tree
(`scripts/generate-nav.mjs` parses it to build `src/nav.generated.ts`). This is unchanged — see
`docs/mkdocs.yml`'s `nav:` and `.github/workflows/docs.yml` for how it fits into the deploy
pipeline.

## Why the extra tooling scaffolding (Next.js, Storybook)

`stack/next/` is an alternate, React-capable surface over `src/frameworks/react/` — not used by
the default build (Vite drives the default build/deploy pipeline), kept so a real Next.js
requirement has a starting point instead of a from-scratch migration. (`stack/nuxt/`, the former
Vue analogue, was removed along with the Vue shell — a Vue meta-framework re-export had no purpose
once nothing in this site was Vue anymore.)

`stories/` + `.storybook/` document React components in isolation, built standalone into
`public/storybook/`. The TypeDoc API-reference generator (`typedoc.json` +
`scripts/fix-api-links.mjs`) was removed with its sole subject (`src/simulations/`); if Rogue Play
grows a TypeScript library worth an API reference, reintroduce it then.

## Why `src/styles/tailwind.css` was added

`postcss.config.js` already wired `tailwindcss` into the PostCSS pipeline, and some components
already used Tailwind utility classes — but no file in this project actually contained an
`@tailwind` directive, so none of that ever generated any CSS. This file fixes that gap directly.
It deliberately omits `@tailwind base` (Tailwind's global reset) since enabling that for the first
time on an already-shipping site is a real visual-regression risk that deserves its own reviewed
change, not a silent side effect of restoring the utility classes that were already written.

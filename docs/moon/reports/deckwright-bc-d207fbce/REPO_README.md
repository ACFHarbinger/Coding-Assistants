# Deckwright

A production atlas for a team of one to three people building an anime-style roguelike deckbuilder. Desktop first, mobile later. The base game is complete without adult art. Explicit cosmetics, if you make them, live in a separate desktop pack. The math background goes into a balance foundry and a combat puzzle about partial information. The drawing practice stays in the artist’s hands, with models used the way a coding agent is used: questions, boilerplate, a pattern you designed, then a draft you edit.

The figures were collected on 10 October 2026. Official numbers, estimates, and store policies are separated on the Sources page. This is a plan, not legal advice.

## Run it

```bash
npm install
npm run dev
```

The dev server listens on [http://127.0.0.1:47231](http://127.0.0.1:47231).

```bash
npm run lint
npm run build
```

## What is inside

- **Atlas** — the recommended path and the three rules that do not move.
- **Market** — genre supply, comps, and a price scratch pad.
- **Avenues** — an explorer that recomputes engine, stores, scope, and the first ninety days from your constraints.
- **Craft** — a 24-week drawing apprenticeship and the Krita / ComfyUI / Blender ladder.
- **Systems** — where optimization and machine learning belong, and where they do not.
- **Roadmap** — exit tests from paper cards to an SFW phone port.
- **Risks** — crowding, payment processors, character age, copyright, scope.
- **Sources** — the ledger.

## Stack

Next.js, TypeScript, Tailwind, and shadcn/ui. The recommendation logic is a pure function in `src/lib/recommend.ts`. Cited material is in `src/lib/research.ts`.

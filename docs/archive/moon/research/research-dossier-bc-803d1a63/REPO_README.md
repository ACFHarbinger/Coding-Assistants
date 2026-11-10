# Deckwright

A production atlas for a team of one to three people building an anime-style roguelike deckbuilder. Desktop first, mobile later. The base game is complete without adult art. Explicit cosmetics, if you make them, live in a separate desktop pack. The math background goes into a balance foundry and a combat puzzle about partial information. The drawing practice stays in the artist’s hands, with models used the way a coding agent is used: questions, boilerplate, a pattern you designed, then a draft you edit.

The figures were collected on 10 October 2026. Official numbers, estimates, and store policies are separated on the Sources page. This is a plan, not legal advice.

This repository contains two complementary deliverables:

1. **The interactive atlas** (Next.js app, below) — a browsable version of the plan with an avenue explorer that recomputes recommendations from your constraints.
2. **The research dossier** (`docs/`) — the long-form, source-backed write-up: market data, every distribution/monetization option with its compliance implications, the engine decision, the ML/optimization programme, the AI-augmented code and art pipeline, the art curriculum, and a gated roadmap with budgets and a risk register. Start at `docs/00-executive-summary.md`.

## Run the atlas

```bash
npm install
npm run dev
```

The dev server listens on [http://127.0.0.1:47231](http://127.0.0.1:47231).

```bash
npm run lint
npm run build
```

## What is inside the atlas

- **Atlas** — the recommended path and the three rules that do not move.
- **Market** — genre supply, comps, and a price scratch pad.
- **Avenues** — an explorer that recomputes engine, stores, scope, and the first ninety days from your constraints.
- **Craft** — a 24-week drawing apprenticeship and the Krita / ComfyUI / Blender ladder.
- **Systems** — where optimization and machine learning belong, and where they do not.
- **Roadmap** — exit tests from paper cards to an SFW phone port.
- **Risks** — crowding, payment processors, character age, copyright, scope.
- **Sources** — the ledger.

## What is inside the dossier (`docs/`)

| File | What it answers |
| --- | --- |
| `docs/00-executive-summary.md` | The recommended default path, the main alternatives, and the decision matrices in one place. |
| `docs/01-market-analysis.md` | Genre size and trajectory, saturation data, comparable titles (mainstream, anime, adult), mobile/handheld data, 2027–2029 outlook, outcome bands. |
| `docs/02-distribution-monetization-compliance.md` | Every realistic storefront and funding channel for an SFW+adult game, the payment-processor situation, age-verification law, Steam's AI and adult rules, three concrete release architectures, pricing, localisation. |
| `docs/03-tech-stack.md` | Engine options (Godot/C#, Unity, code-first) with a weighted matrix, the simulation-first architecture, mobile/console export realities, tooling and hardware costs. |
| `docs/04-ml-and-optimization.md` | Balancing as an optimization problem, search/RL agents as playtesters, constraint-based PCG, telemetry, and what not to build. |
| `docs/05-ai-augmented-development.md` | The coding-agent setup (Cursor/Claude Code/Codex + Godot MCP) and the artist-in-the-loop art pipeline: an autonomy ladder for art agents on Krita MCP, ComfyUI MCP, Blender MCP, personal LoRAs, ControlNet, provenance manifests and disclosure. |
| `docs/06-art-learning-path.md` | A from-scratch curriculum for anime-style digital art tied to the game's asset needs, and how to use AI as a tutor without outsourcing the learning. |
| `docs/07-roadmap-budget-risks.md` | Gate-based roadmap; budget envelopes; 1/2/3-person team configurations; KPIs; risk register; three plan variants side by side. |
| `docs/08-sources.md` | Dated source list. |

Market numbers in the dossier are third-party estimates (review-multiplier models from VG Insights, Alinea, GameDiscoverCo and similar trackers) unless stated as official; treat them as order-of-magnitude.

## Stack

Next.js, TypeScript, Tailwind, and shadcn/ui. The recommendation logic is a pure function in `src/lib/recommend.ts`. Cited material is in `src/lib/research.ts`.

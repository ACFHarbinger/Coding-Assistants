# Anime Roguelike Deckbuilder — Research & Production Plan

A research-backed plan for a 1–3 person team building an anime-style roguelike deckbuilder
(Slay the Spire / Monster Train lineage) with SFW and optional adult cosmetic content,
shipping desktop first and mobile second, using the team's mathematical-optimization and
machine-learning background as a product differentiator, and using AI agents as
collaborators in both programming and art — with the artist and engineer kept in the
driver's seat.

The plan exists in two forms in this repository:

- **The written plan** in [`docs/`](docs/) — the full analysis, options, numbers and sources.
- **A browsable brief** — a Next.js site (`app/`, `components/`, `lib/plan-data.ts`) that
  presents the same research as an interactive overview with a revenue calculator.

All market figures were collected on **2026-10-10**. Every number in the written plan is
sourced in [`docs/08-sources.md`](docs/08-sources.md); third-party sales estimates are
labelled as estimates. Nothing here is legal or financial advice.

## The written plan

| Doc | What it answers |
| --- | --- |
| [00 — Executive summary & decision matrix](docs/00-executive-summary.md) | The recommended path, the alternatives, and why. Read this first. |
| [01 — Market analysis](docs/01-market-analysis.md) | How big and how crowded the genre is, who is winning, what the trend lines say for 2027–2028. |
| [02 — Distribution & monetization](docs/02-distribution-and-monetization.md) | Every viable storefront (PC, adult, mobile, subscription), the payment-processor situation, age-verification law, pricing, and how to split SFW/adult content. |
| [03 — Tech stack](docs/03-tech-stack.md) | Engine options with trade-offs, recommended architecture (deterministic rules core + simulation harness), mobile strategy, modding, and the agentic coding setup (Godot MCP, skills, CI). |
| [04 — ML & optimization opportunities](docs/04-ml-and-optimization-opportunities.md) | Concrete features and internal tools where OR/ML gives you an edge: automated balancing, constraint-based run generation, diverse reward offers, player modelling, LLM-authored content behind hard validators. |
| [05 — AI-assisted art pipeline](docs/05-ai-assisted-art-pipeline.md) | The Krita + ComfyUI + MCP workflow, the "autonomy ladder" for art (mirroring how devs use coding agents), per-asset recipes, model choices, hardware, provenance and legal compliance. |
| [06 — Art learning roadmap](docs/06-art-learning-roadmap.md) | A from-zero curriculum for anime-style digital art tied to production milestones, and how to use AI as a tutor without letting it draw for you. |
| [07 — Production plan](docs/07-production-plan.md) | Phases with exit criteria, team roles, budget, KPIs, risk register. |
| [08 — Sources](docs/08-sources.md) | Links for every claim. |

### The short version

- **Genre:** booming demand (Slay the Spire 2 is the #1 Steam title by units in 2026) but
  supply has grown ~20x since 2019; the median new entrant grosses under $20k. You win by
  being clearly differentiated, not by being another competent clone.
- **Recommended path:** Steam-first premium release of a SFW-core game, built in **Godot 4.6**,
  with adult cosmetics shipped as an opt-in, age-gated, off-Steam-hosted layer sold through a
  separate entity; mobile (SFW only) after PC 1.0; DLsite/own-store as secondary adult channels.
- **Differentiator:** a deterministic rules engine designed for simulation from day one, so
  balancing, run generation and reward offers are driven by optimization and learned agents —
  a thing most teams in this genre cannot do and a credible marketing story.
- **AI usage:** agents write code against a spec and a test harness; agents drive Krita and
  Blender through MCP to execute *your* asset recipes on *your* drawings; nothing player-facing
  ships that a human has not designed, edited and approved. This keeps you on the right side of
  Steam's disclosure rules, US copyright doctrine and the EU AI Act, and it is also how you
  actually learn to draw.

## The browsable brief (Next.js)

```bash
npm install
npm run dev -- --port 43123
```

Open [http://127.0.0.1:43123](http://127.0.0.1:43123). The site compares commercial avenues,
storefront rules, engines, a simulation-first use of optimization and machine learning, and an
art practice where generative tools work inside drawings you can still correct.

Scripts: `npm run dev` (development server), `npm run build` (production build),
`npm run lint` (ESLint).

### Where the two forms differ

Both argue for a premium, Steam-first, Godot 4 game with a simulation-first rules core and an
artist-directed AI pipeline. They differ on a few judgement calls, which are worth seeing side
by side:

| Topic | Site | Written plan |
| --- | --- | --- |
| Rules-engine language | Single C# assembly shared by client and balance lab | GDScript first; port to C# or Rust/PyO3 only if measured sim throughput demands it |
| Launch content | One character | 1 at demo, 3 at Early Access, 4–5 at 1.0 (StS1 precedent) |
| Launch price | ~$18–$20 | $14.99–$19.99 at EA, $19.99–$24.99 at 1.0 |
| Adult edition | Separate build on an adult-tolerant store | Same, plus a free off-Steam patch (Kagura model), DLsite "partial AI use" classification, separate entity/bank, excluded-themes policy |

## Repository layout

```
README.md
docs/                      # the written plan (00–08)
app/ components/ lib/      # Next.js brief (shadcn/ui, Tailwind); lib/plan-data.ts holds the site's figures
```

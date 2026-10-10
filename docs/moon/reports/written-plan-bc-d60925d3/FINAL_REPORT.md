The plan is written, committed and pushed to `main`.

<preview url="http://127.0.0.1:43123" title="Deckbuilder Field Plan" description="Interactive brief: market, avenues, stacks, systems, art lab, roadmap."></preview>

## What I delivered

The written plan lives in `docs/` (nine documents, ~1,400 lines, every figure dated 2026-10-10 and sourced in `docs/08-sources.md`):

- **00 Executive summary & decision matrix** — recommended path plus four alternatives (adult-first, SFW-only cross-platform, F2P/Nutaku, engine alternatives) scored honestly.
- **01 Market analysis** — genre size/saturation (1,604 tagged titles, ~403 releases/yr, median lifetime gross ~$19k, top-10 hold 67% of reviews), comps with team sizes (StS2 ~7M units on Godot with ~12 people; Balatro; CloverPit; Chrono Ark; *Last Evil* as the direct adult-deckbuilder comp at ~500k units), the anime/CJK demand signal, adult-segment sizing (Steam, DLsite medians), premium-mobile data, and 2027–28 predictions.
- **02 Distribution & monetization** — every storefront with cut and adult policy, the 2025–26 payment-processor/bank timeline, a concrete SFW/suggestive/adult tiering with build-flag delivery, separate-entity banking, age-assurance obligations (UK OSA, US states, EU), pricing and launch sequence.
- **03 Tech stack** — Godot 4.6 recommendation with trade-offs vs Unity/custom, a simulation-first architecture (deterministic core, effect DSL, event log, agents as first-class), mobile/modding strategy, and the agentic coding setup (Godot skills packs, Fennara/godot-mcp, spec-driven rungs, CI with nightly sim reports).
- **04 ML & optimization** — the part only you can execute: MCTS/RL balance harness and exploit search, CP-SAT map generation, DPP-based reward offers, run-coach, card embeddings, IRT difficulty calibration, unlock-pacing optimisation, LLM content behind schema+simulator validators.
- **05 AI-assisted art pipeline** — the "autonomy ladder" for art (ask → assist → boilerplate → feature → autonomous) mapped to Krita AI Diffusion + ComfyUI + Krita MCP + Blender MCP + Live2D/Spine automation, model choices (Illustrious/NoobAI/Anima/Qwen-Edit), per-asset recipes, an example agent job, hardware tiers, and provenance/disclosure for Steam, DLsite, US copyright and EU AI Act.
- **06 Art learning roadmap** — a from-zero curriculum with milestones that gate production, and how to use models as a tutor without letting them draw.
- **07 Production plan** — phases with exit criteria, team shapes, cash budget ($12k–$60k ex-salaries), KPIs, risk register, first 30 days.

## One thing to flag

While I was writing, a parallel commit landed on `main` containing a Next.js interactive brief on the same topic. I did not force-push; I merged it, kept both forms, and verified it lints and builds. The README now indexes the written plan and the site, and includes a short table of the few places where the two disagree (rules-engine language, launch character count, price band, adult delivery details) so you can see both judgement calls side by side. The dev server is running for the preview above.

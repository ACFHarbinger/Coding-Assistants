# 00 — Executive summary & decision matrix

Data date: 2026-10-10. Sources in [08-sources.md](08-sources.md).

## 1. The situation in five facts

1. **Demand is at an all-time high.** Slay the Spire 2 entered Early Access on 2026-03-05, sold
   3M units in its first week and ~7M (~$140M) by June, becoming the #1 Steam title by units for
   2026 YTD — made by a ~10–12 person team on Godot. Balatro (solo dev) is at ~6M Steam units and
   another ~3.1M downloads / ~$21M on mobile. Monster Train 2 (Shiny Shoe) passed 500k.
2. **Supply has exploded.** 1,604 Steam titles carry the "Roguelike Deckbuilder" tag (835
   released, 769 announced). 253 shipped in the first 7.5 months of 2026 (~403/yr annualised,
   vs 18 in 2019). Median launch price has compressed from $17.99 (2020) to $9.50 (2026 YTD).
3. **Outcomes are a power law.** The top 10 titles hold 67% of all genre reviews. Only ~11% of
   released titles reach 1,000 reviews (down from ~1 in 6 in 2024). The median released paid
   title's estimated lifetime gross roughly halved from ~$37k (2024) to ~$19k (2026). Yet 40%
   clear 100 reviews — materially better than the Steam-wide baseline — because the audience is
   large and loyal.
4. **Adult content is viable but financially fragile.** Steam hosts ~9.7k adult games (1,656
   released in 2025 alone) and "Last Evil", an adult anime deckbuilder from 2020, is estimated at
   ~500k units. But since July 2025 the card networks/processors have forced delistings on Steam,
   deindexing on itch.io, Visa/Mastercard loss at DLsite, rule tightening at SubscribeStar
   (Mar 2026) and retroactive takedowns at pixivFANBOX (Sep 2026); Japanese banks have begun
   bouncing Steam payouts to adult developers. Mobile stores prohibit sexual content outright.
5. **The tools you want exist now.** Godot 4.6 (Jan 2026) is production-ready for premium 2D
   on desktop and mobile with no fees. Krita AI Diffusion (v1.53, Aug 2026) runs Illustrious /
   NoobAI / Anima / Flux 2 / Qwen-Edit locally via ComfyUI with control layers, regions, live
   painting and custom workflows; a Krita MCP bridge exposes it to agents. Blender, Godot, Spine
   and Live2D all have MCP servers. Steam's Jan 2026 disclosure update explicitly exempts
   "efficiency" tooling and only requires disclosure of AI-generated content players consume.

## 2. Recommended path (Option A)

**A Steam-first, premium, SFW-core anime deckbuilder with an opt-in adult cosmetic layer, built
on Godot 4.6 around a simulation-first rules engine, with mobile (SFW) after PC 1.0.**

| Dimension | Recommendation | Why |
| --- | --- | --- |
| Core product | Premium single-player roguelike deckbuilder, 1 playable character at demo, 3 at Early Access, 4–5 at 1.0; ~20h to "see most content", strong meta-progression and a daily seeded run | Matches genre expectations and the content budget of 1–3 people; StS1 shipped with 3 characters |
| Hook (gameplay) | A mechanical twist that is *legible in a 10-second clip* and is enabled by your OR/ML strengths (see [04](04-ml-and-optimization-opportunities.md)): e.g. "every run is a solved puzzle the game designed for you", visible synergy graph, run-coach | Genre is saturated with competent clones; the top 2026 breakouts (CloverPit, 9 Kings, StarVaders) each have a one-sentence hook |
| Hook (aesthetic) | Anime-style with a *specific* sub-style you commit to (e.g. 90s cel / modern "light-novel" / painterly) and a cast of 4–6 characters with strong silhouettes | Anime is a demand signal (Simplified Chinese is the #1 Steam language at 33.7% of active accounts; Japan is a top-5 growth market), but "generic AI anime" is a negative signal |
| Adult content | Cosmetic only (alt outfits, gallery CGs, voice lines), never gameplay-gating; **SFW build on Steam; adult layer delivered as a free off-Steam patch (Kagura model) and/or as a full edition on DLsite / own store; separate legal entity and bank account for adult revenue; hard themes list excluded** | This is what currently survives processor pressure; keeps the Steam page, the mobile build and press coverage clean; cosmetic-only means losing the channel never breaks the game |
| Engine | Godot 4.6, GDScript for game/UI, rules engine as a pure, headless, deterministic module (GDScript first; port hot paths to C# or Rust GDExtension only if simulation throughput demands it) | Zero fees, Mega Crit proved it at scale, best agent-tooling ecosystem outside Unity, native Linux/Steam Deck, mature Android/iOS export since 4.6 |
| Price | $14.99–$19.99 at Early Access, $19.99–$24.99 at 1.0, mobile $9.99 | Median launch price is $9.50 but every top-20 earner is $14.99–$24.99; price signals quality |
| Launch sequence | Steam page → art/dev-log cadence → demo at Steam Next Fest with ≥5k wishlists in hand → Early Access at ≥15k wishlists → 1.0 → mobile → consoles via porting partner if 1.0 justifies it | Next Fest amplifies momentum you already have (median gain for <1k-wishlist entrants: 322; for 10k–99k: 5,215) |
| Funding | Self-fund pre-production; raise (publisher or Kickstarter) only after a demo exists; prefer no-recoup splits (Hooded Horse style 65/35) over advances | 2026 market data: dev share 57.9% with an advance vs 67.9% without; 94.7% of advances are recouped, 37% with full-stop recoupment |
| AI in code | Spec-driven agentic development (Cursor / Claude Code / Codex) with Godot skills packs, a Godot MCP for live editor feedback, and a headless test + simulation harness as the agent's ground truth | Agents are reliable when they can run the game and the sims; unreliable when they can only read files |
| AI in art | "Autonomy ladder": you draw design sheets and keys; agents and diffusion models execute *recipes* on your work (render passes, variants, expressions, backgrounds from Blender blockouts) inside Krita via MCP; everything stays layered and human-edited; full provenance log per asset | Keeps authorship (copyright), keeps the Steam disclosure honest and short, and is the only way the learning goal gets met |

## 3. The alternatives, honestly compared

| Option | Description | Upside | Downside | Verdict |
| --- | --- | --- | --- | --- |
| **A. Steam-first SFW core + opt-in adult layer** (recommended) | Above | Largest audience, press-safe, mobile-compatible, adult revenue is upside not dependency | Two content tracks to maintain; patch logistics; UK/US age-gating for the adult layer is on you | **Do this** |
| **B. Adult-first** (DLsite + own store + Nutaku, SFW Steam edition later) | Design for the adult audience; Steam gets a cut-down edition | Less competition per title; DLsite median sales for *games* (403 units) is far above Steam's long tail; devoted buyers; Japanese market access | DLsite has no Visa/MC since 2024 and overseas remittance friction; AI-generated works are segregated to a separate "AI floor"; processor and bank risk is existential, not marginal; no mobile; closes most publisher/press doors | Only if the adult content *is* the product. For this team's goals it is the wrong primary bet; keep it as a secondary channel |
| **C. SFW-only, cross-platform from day one** | Drop adult content entirely; target Steam + iOS/Android + Apple Arcade pitch | Simplest legal/payment surface; subscription deals (Apple Arcade, Play Pass, Netflix) are reachable; fully publisher-friendly | Loses a real, under-served niche (anime + deckbuilder + adult cosmetics) that would give the game a distinct audience and higher ARPU | Reasonable fallback. Build A so that flipping to C is a config change |
| **D. F2P / live-ops on Nutaku + mobile** | Gacha-style cosmetics, LiveOps | Nutaku reports studios treating adult as a growth channel; high ARPU | Needs analytics, UA spend and content treadmill a 1–3 person team cannot sustain; gacha triggers gambling regulation in several jurisdictions; wrong product for the genre's buyers | Do not |
| **Engine: Unity 6** | Instead of Godot | Best mobile SDK/analytics coverage; largest hiring pool; 52% of Next Fest indies | Pricing/trust history; Personal tier capped at $200k revenue/funding; heavier builds; nothing in this design needs Unity's advantages | Choose only if you already know Unity deeply |
| **Engine: custom framework** (MonoGame/FNA, LÖVE, Bevy) | Balatro = LÖVE, StS1 = libGDX | Total control; tiny binaries; Rust/Bevy fits a simulation-first design well | You build UI, animation tooling, mobile plumbing and store integrations yourself; worst agent-tooling support; Mega Crit left libGDX precisely for these reasons | Not for a 1–3 person team that also wants to learn art |

## 4. What makes this plan specifically yours

- **Simulation-first architecture** → automated balance, degenerate-combo search, run generation
  by constraint solving, diverse card offers via determinantal point processes, and a
  "run-coach" trained on your own agents' play. Few teams in this genre do this; it is both a
  quality lever and a marketing narrative ("the game that was balanced by a million bots and a
  solver").
- **Artist-in-the-loop AI pipeline** → you produce the design sheets, line and key colour; agents
  run your render/variant recipes through Krita and Blender MCPs; every asset keeps its layers,
  prompt/seed/model log and human-edit record. This is how a programmer becomes an artist while
  shipping, and it yields a defensible disclosure statement for Steam and a copyrightable work.
- **Two-track content with one code path** → `content_rating` is a build flag and a runtime
  entitlement, not a fork. Mobile builds compile without adult assets; Steam builds ship SFW
  and read the adult pack from a user-installed patch directory; DLsite builds bundle it.

## 5. Key risks (full register in [07](07-production-plan.md))

1. **Genre saturation / discoverability** — mitigated by a legible hook, a committed art style,
   a demo-first marketing plan, and Chinese/Japanese localisation at Early Access.
2. **Payment-processor and bank risk on adult revenue** — mitigated by cosmetic-only adult
   content, a separate entity/bank, excluded-themes policy, multiple adult channels, and a design
   in which losing all adult revenue does not kill the game.
3. **Art quality bar** — anime buyers are sensitive to off-model art and to obvious AI output;
   mitigated by the learning roadmap, a style LoRA trained on your own work, strict review, and
   budget for a contract artist for key art if needed.
4. **Scope** — 1–3 people; mitigated by a vertical slice gate, content budgets per milestone,
   and agents used for breadth (variants, boilerplate) rather than depth.
5. **Regulatory drift** (UK OSA, US state age-verification, EU AI Act Art. 50 from Aug 2026) —
   mitigated by age-assurance vendor on your own store, geo-controls, machine-readable marking on
   generated outputs, and a provenance log.

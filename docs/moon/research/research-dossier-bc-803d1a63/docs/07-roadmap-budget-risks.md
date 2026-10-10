# 07 — Roadmap, Budget, Team Configurations, Risks

Phases are gated by evidence, not dates. For calibration only: Slay the Spire 1 took ~2 years to Early Access and a further year to 1.0 (2 people + contractors); Balatro took a solo developer roughly 2+ years; Monster Train 2 took a small studio ~2 years; Slay the Spire 2 took 4+ years including an engine switch. A 1–3 person team should expect the path below to span the same order of magnitude; what the gates control is *when you find out* that something is not working.

## 1. Phases and gates

### Phase 0 — Hook and scope
- Output: a two-page concept with the one-sentence hook, the "why this and not Slay the Spire 2" answer, the cast (adult characters by design), the SFW/adult layer boundary, target price, platform order, and the ten comparables with numbers from `01`.
- Paper/Tabletop-Simulator prototype of the core twist; three outside players.
- Set up: repo, `AGENTS.md`, CI skeleton, agent configs; Drawabox Lesson 0 and Gate A from `06` start now.
- **Gate 0 (go/no-go):** the hook is explainable in one sentence to a stranger who then asks a follow-up question; outside players want a second paper run. If not, change the hook, not the genre.

### Phase 1 — Playable prototype (ugly on purpose)
- Headless core (`core/`, effect DSL, event sourcing, RNG streams), `sim-cli`, heuristic + MCTS policies, golden replays; a programmer-art Godot client with mouse/controller/touch parity; one character, ~40 cards, ~12 enemies, one act.
- Art: Gates A–C; agent harness v0 (templates, study log, Blender reference scenes). Tooling cap: ≤15% of your time.
- Mobile smoke test: export the prototype to Android/iOS to learn Godot C# mobile limits early.
- **Gate 1:** ≥5 of 8 external testers finish a run and request another; sim throughput target met; mobile export compiles and runs. If the loop is not fun with placeholder art, nothing downstream fixes it.

### Phase 2 — Vertical slice and public presence
- One act at near-final quality: ~80 cards, 20 enemies, 2 bosses, events, shop, map; visual bible written; Gates D–F reached; style LoRA v1 trained from your first finished pieces; first production card art through the L2 pipeline.
- Balance report in CI; Bayesian balancer on act-1 parameters.
- Steam page live (SFW, M-rated content), trailer v1, Discord, X/Bluesky, Bilibili account; adult layer announced only on owned channels. Begin CN/JP localisation vendor selection.
- Start publisher conversations (Mango Party / Kagura / Shiravune-class for anime+adult; Hooded Horse / Playstack / Big Fan-class for SFW) in parallel; they need exactly this slice.
- **Gate 2:** 3,000+ wishlists within the first ~6 weeks of the page being live from organic + a few content-creator keys; demo median session ≥25 minutes; decide the adult release architecture (Option A/B/C in `02` §5) with current policy re-verified; decide self-publish vs publisher.

### Phase 3 — Production to Early Access
- Three acts; character 1 complete, character 2 playable; ~200 cards, 60 enemies, 9 bosses, 40 events, ascension 0–10; Deck Verified checklist; achievements; cloud saves.
- Art Gates G–H; character LoRAs; enemy rigs; backgrounds via Blender blockouts; adult variant costumes drawn in the same documents; marketing capsule hand-finished.
- Constraint-based map/encounter generation; learned judgment policies; persona agent population; localisation CN/JP in; pseudo-loc for the rest.
- Demo + Steam Next Fest (enter only with ≥7–10K wishlists or you are below the algorithm's lift threshold); creator outreach; festivals (Tiny Teams, Indie Cup, BitSummit if JP angle, WePlay for CN).
- Build the adult content pack as a PCK with a manifest; produce the Option-A AO DLC submission *or* Option-B 18+ build, depending on Gate 2.
- **Gate 3:** ≥15K wishlists for a self-published EA launch at $14.99 (≥25K preferred); Next Fest performance in the top quartile of deckbuilder demos by wishlist gain; review build from 20 testers ≥85% "would recommend"; mobile build runs the full act 1 on a mid-range Android at 60 fps.

### Phase 4 — Early Access → 1.0
- EA launch (10–15% launch discount, no further discount for 30+ days); weekly telemetry + sim balance report; monthly content patches; character 3; ascension to 20; daily/weekly seeded challenges; endless or alt-ending mode.
- Adult layer release ≈ 4–8 weeks after EA launch once reviews and the Steam relationship are stable (Option A), or at EA launch on GOG/DLsite (Option B).
- Remaining localisations; OST DLC; supporter cosmetic pack; port investigation for Switch (W4 / porting partner) and the mobile UI pass.
- **Gate 4 (1.0):** win-rate bands within target across characters and ascension tiers on telemetry; <2% of reviews mention balance as a negative; crash-free sessions ≥99.5%; content complete; the "1.0 launch" is treated as a second launch with its own press/creator push.

### Phase 5 — Post-1.0
- Mobile SFW premium port ($7.99–9.99; Apple Arcade / Netflix / Play Pass conversations if Steam numbers justify); Switch SKU; a paid content DLC (new character + act) using the now-mature pipeline; re-train style LoRA from the finished game's art for the DLC.
- Decide whether the direct 18+ store (own site + adult processor + age-assurance vendor) is worth operating based on GOG/DLsite/DLC attach data.

## 2. Budget

Three envelopes, cash out of pocket, excluding founder living costs (the dominant real cost). Platform cuts are not costs here; they come off revenue.

| Line | Lean (solo) | Standard (2 people) | Funded (3 + contractors) |
| --- | --- | --- | --- |
| Engine, IDE, agents (Godot free; Cursor/Claude/Codex subscriptions; API usage for agents) | $600–1,500/yr | $1,500–3,500/yr | $3,000–8,000/yr |
| GPU: local 24 GB card **or** rented hours | $0 (existing) – $2,500 | $2,500 + $500 cloud | $3,500 + $2,000 cloud |
| Mac Mini + Apple Developer ($99/yr) + Google Play ($25) | $800 | $800 | $800 |
| Art tooling: tablet; Spine Pro $379 (or Essential $69); Krita free; CSP ~$50; Aseprite $20; Live2D indie ~$91/yr if used | $200–600 | $600–1,200 | $1,200–2,500 (pen display) |
| Art learning: Proko courses, books, optional NMA/mentorship | $300–600 | $300–600 | $600–1,500 |
| Contract illustration for hero pieces (if Gate F says so): $150–600 per finished piece | $0–3,000 | $2,000–8,000 | $8,000–25,000 |
| Music + SFX (composer flat fee or rev-share; SFX packs) | $500–3,000 | $3,000–10,000 | $10,000–25,000 |
| Localisation CN + JP professional (card games run 30–60K words; ~$0.08–0.15/word), remaining languages MT + human review | $4,000–10,000 | $6,000–15,000 | $12,000–30,000 |
| Steam Direct ($100/app; DLC free), GOG/DLsite (none), IARC (free) | $100–200 | $100–200 | $200 |
| Trailer, capsule polish, key art (outsourced parts) | $500–2,000 | $2,000–6,000 | $6,000–15,000 |
| Marketing: festival fees, creator keys/tools, small paid tests, CN community help | $500–2,000 | $3,000–10,000 | $15,000–40,000 |
| Company, accounting, contracts (incl. adult-content review of ToS/age policy) | $1,000–2,500 | $2,500–5,000 | $5,000–12,000 |
| Porting (Switch) — usually rev-share or $20–60K fixed, post-1.0 | deferred | deferred | $0–60,000 |
| Age-assurance vendor + adult processor (only if a direct 18+ store is opened) | deferred | deferred | $2,000–10,000 setup + per-check fees |
| **Total cash (excluding salaries)** | **~$9K–30K** | **~$25K–65K** | **~$70K–230K** |

Salaries/opportunity cost dominate: two people for ~2.5 years at modest indie compensation is $200–400K of value. A publisher deal or Early Access revenue is the usual bridge; the Standard envelope assumes one or both.

## 3. Team configurations

### Solo (you)
- You: code, systems, ML, art (per `06`), production, marketing. Contract: music, CN/JP localisation, maybe hero illustrations, trailer.
- Risks: art quality ceiling early; marketing starves; adult-layer compliance admin eats weeks.
- Scope discipline: one character at EA, two at 1.0; 150–200 cards; cel-shaded style; ship Option C or A, never B at launch.
- Best use of AI: everything in `05`; the harness pays back fastest here.

### Duo A: you + artist/animator (strongest for this product)
- Partner owns the visual bible, hero art, rigs, marketing visuals; you still draw cards/props/backgrounds and run the pipeline, which keeps you learning and doubles throughput.
- The partner must be comfortable with the artist-in-the-loop AI pipeline *and* with the adult layer; agree this before anything else.
- Contract: music, localisation, trailer edit.

### Duo B: you + designer-producer-marketer
- Partner owns content design (cards/encounters/events), community, creator outreach, store pages, CN/JP community management; you own code/ML/art pipeline.
- Better for Gate 2/3 wishlist outcomes; weaker on art ceiling (budget for contract hero art).

### Trio: you + artist + designer/marketer
- The configuration that most comparables at the Target/Upside bands actually had (Mega Crit at StS1 time was two founders + contractors; Shiny Shoe larger).
- Requires the Funded envelope or a publisher; otherwise equity splits with vesting and a written "what happens if we run out of money" clause.

Whatever the configuration: sign IP assignment and revenue-share agreements before any adult content exists, and keep the adult pack's source files in a separately access-controlled location (contractors frequently decline to be associated with it).

## 4. KPIs by phase

| Phase | Leading indicators | Thresholds (self-publish) |
| --- | --- | --- |
| 1 | tester re-play rate; sim runs/min; export success | ≥60% replay; targets in `04` §1 |
| 2 | wishlists/week; demo median playtime; Discord joins; CN/JP interest | ≥500/week organic after announcement spike; ≥25 min |
| 3 | total wishlists; Next Fest peer rank; creator videos; tester recommend % | ≥15K; top quartile; ≥10 videos >5K views; ≥85% |
| 4 (EA) | week-1 units ÷ launch wishlists; review % at 100 reviews; refund rate; DLC attach | ≥10%; ≥85%; ≤8%; ≥15% |
| 5 | mobile units; Switch units; DLC revenue share | per `01` §3–4 |

## 5. Risk register

| # | Risk | Likelihood | Impact | Mitigation / trigger |
| --- | --- | --- | --- | --- |
| 1 | Genre saturation: competent game, no audience (the Bramble Royale outcome) | High | High | Gate 0 hook test; Gate 2/3 wishlist thresholds are hard stops; anime + adult community as a second discovery channel; CN/JP localisation early |
| 2 | Adult layer delisted or rejected on Steam | Medium | Medium | Cosmetic-only, separable pack; Option B ready as a configuration; never market the adult layer on Steam; re-verify policy at every gate |
| 3 | Characters read as minors to a reviewer/bank | Low–Medium | Severe | Design rule (adult body types/faces, stated ages, adult contexts); external review of the cast before the Steam page goes live |
| 4 | Payment/payout disruption (bank, processor) | Low–Medium | High | Business bank account with a bank that serves game studios; secondary payout rails (Wise/Payoneer where supported); storefront diversification |
| 5 | AI-art backlash | Medium | High | Nothing ships unfinished by a human; personal adapters only; manifest-driven honest disclosure; hero art and marketing art are hand-painted |
| 6 | Art never reaches shippable (founder learning curve) | Medium | High | Gate F check; contract illustrator budget line; style chosen to tolerate imperfection; Duo A configuration |
| 7 | Godot C# mobile export inadequate | Medium | Medium | Mobile smoke test in Phase 1; engine-agnostic core; fallbacks in `03` §4 |
| 8 | Tooling rabbit hole (harness, ML infra) | High | Medium | Tooling time caps per phase; every tool must serve the next gate |
| 9 | Balance disasters at EA | Medium | Medium | Sim population + golden replays + telemetry from day one; bands not scalars |
| 10 | Age-verification law reaches storefront-sold games | Low–Medium | Medium | Sell via stores; no direct adult store until it can afford a vendor; EU wallet-compatible flow when it exists |
| 11 | Publisher terms that strip IP or adult rights | Medium | Medium | Never assign IP; carve the adult layer out of SFW publisher deals explicitly; term-limited licences |
| 12 | Key-person risk (1–2 people) | High | High | Everything in git; CI builds; documented pipelines; agents reduce bus factor for *routine* work only |
| 13 | Live-generated AI content temptation | Low | Severe for AO | Hard rule: none at runtime; `04` §7 |
| 14 | Solo burnout | High | High | Gates make stopping or re-scoping a decision rather than a collapse; ship a small SFW thing first if needed |

## 6. The three plan variants in one view

| | Variant 1: Lean solo, SFW-first | Variant 2: Duo, Steam-native A | Variant 3: Funded trio, split edition B |
| --- | --- | --- | --- |
| Team | You | You + artist | You + artist + designer/marketer |
| Adult layer | Option C → A post-EA | Option A (AO DLC) | Option B (GOG/DLsite 18+ Edition) + Steam SFW |
| Platforms | Steam → mobile SFW | Steam + Deck → mobile → Switch | Steam + GOG + DLsite → mobile → Switch/PS |
| Content at 1.0 | 1–2 chars, ~180 cards | 3 chars, ~250 cards | 3–4 chars, ~300 cards, co-op considered |
| Price | $12.99–14.99 | $14.99 | $14.99–19.99 |
| Cash budget | $9–30K | $25–65K | $70–230K |
| Realistic band (`01` §6) | Floor–Target | Target | Target–Upside |
| Biggest risk | marketing starvation | art/AI pipeline execution | money and coordination |

Default recommendation: start as Variant 1 through Gate 1 (it is almost entirely code and fundamentals practice, which is exactly where you are strongest and most in need of reps), and convert to Variant 2 at Gate 2 if the slice and wishlists justify a partner. Keep Variant 3's distribution architecture (Option B) buildable by configuration from day one.

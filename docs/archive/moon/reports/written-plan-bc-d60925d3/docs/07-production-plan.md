# 07 — Production plan: phases, roles, budget, KPIs, risks

Effort is expressed in person-months (PM) of focused work for a 1–3 person team using agents
heavily for breadth. Reference points: Slay the Spire 1 took two people ~2 years to EA plus ~1 year
of EA; CloverPit was two people; Balatro was one. Ranges here assume one engineer-artist
(you) plus 0–2 collaborators (a second programmer/designer and/or a part-time artist or composer).

## 1. Team shapes

| Shape | Who does what | Comment |
| --- | --- | --- |
| **Solo** | You: engine, design, art, marketing; contractors: music/SFX, CJK localisation review, legal | Viable (Balatro, Last Evil); slowest; art learning competes with programming time; agents carry boilerplate |
| **Duo** (recommended) | You: architecture, sim/ML, art direction and most art; Partner: gameplay programming/UI/content tooling *or* design + community + production | Halves the critical path; still cheap |
| **Trio** | Duo + a part-time anime artist/animator from M-D onward (key art, rigging, polish) | Best art outcome; add only once the pipeline and style are defined so the artist works *in* your recipes |

Roles that must exist regardless of headcount: producer (scope owner), designer-of-record for
balance (the sim harness makes this tractable), community/marketing owner (weekly cadence),
legal/finance owner for the two-entity structure.

## 2. Phases and exit criteria

### Phase 0 — Foundations (≈ 2–3 PM)

- Decide hook, sub-style, cast of 4–6, excluded-themes policy, content tiers.
- Repo per [03](03-tech-stack.md) §2; deterministic core with 20 cards, 5 enemies, 1 act;
  replay format; random/heuristic agents; nightly sim report in CI.
- Agent tooling installed (skills pack, Godot MCP, `AGENTS.md`), Krita + ComfyUI + Krita MCP,
  Blender MCP; provenance log; first recipes written by hand.
- Art: Phase A–B of [06](06-art-learning-roadmap.md) begins; placeholder art only.
- **Exit**: a bot can play a seeded run headless at ≥ 1,000 games/min; you can play it in Godot
  with placeholder art; a 10-minute playtest with 5 strangers finds the hook "interesting".

### Phase 1 — Vertical slice (≈ 4–6 PM)

- One character, 60–75 cards, 15 enemies incl. 1 elite + 1 boss, 1 act with the map solver,
  rewards via DPP, relics (15), events (8), shop, rest.
- MCTS agent; pick/win stats; exploit search; first balance pass by optimiser.
- Final-quality art for the protagonist (M-B/M-C), card frames, first 20 card illustrations,
  one background; UI theme; VFX set v1; music direction with composer.
- Steam page live at the end of the slice (10 screenshots, 30-second loop, capsule art — the
  capsule is the single most important image; commission it if yours is not there yet).
- **Exit**: 30-minute runs feel complete; ≥ 70% of testers want "one more run"; capsule/page
  converts ≥ 20% of visits to wishlists in the first week; weekly dev-log cadence running.

### Phase 2 — Demo & audience (≈ 3–4 PM)

- Demo = vertical slice polished; daily seed; codex with synergy web; CJK UI font chains and
  machine-translated strings with human review of the demo subset.
- Localise store page (zh-Hans, ja, ko, de, fr, es, pt-BR, ru).
- Streamer keys 2 weeks before Next Fest; enter Next Fest with ≥ 5k wishlists.
- **Exit**: ≥ 10–15k wishlists after Next Fest; median demo session ≥ 25 min; demo review
  sentiment ≥ 90% positive; adult-tier content policy legally reviewed; adult entity + bank +
  PSP + age-assurance vendor in place if proceeding with the adult tier.

### Phase 3 — Early Access build (≈ 6–9 PM)

- 3 characters (~75 cards each), 3 acts, 45 enemies, 3 bosses/act options, 60 relics, 30 events,
  ascension 0–10, Steam Workshop + base mod lib, telemetry (opt-in), leaderboards with replay
  verification, cloud saves, Steam Deck verified checklist.
- Learned policy agent; run-coach beta; bandit-based balance patches.
- Art at M-E/M-F; adult cosmetic tier v1 (free patch) if proceeding; artbook pages accumulate.
- **Exit**: EA launch at ≥ 15k wishlists; first-week reviews ≥ 85% positive; crash-free sessions
  ≥ 99.5%; a published EA roadmap you can keep.

### Phase 4 — Early Access to 1.0 (≈ 6–9 PM, 9–15 months calendar is typical for the genre)

- +1–2 characters, alternate acts, ascension to 20, full localisation, soundtrack, artbook,
  mod docs, accessibility pass, controller polish.
- Adult paid cosmetic pack on own store/DLsite (if proceeding); GOG at 1.0.
- **Exit**: 1.0 with ≥ 90% positive reviews; ≥ 3 distinct winning archetypes per character in
  telemetry; content budget met.

### Phase 5 — Post-1.0 (ongoing)

- Mobile SFW port (≈ 2–4 PM incl. store work) if PC ≥ ~50k units; Apple Arcade pitch.
- Expansion (new character + act) authored with the LLM-behind-validators pipeline.
- Console via partner if PC ≥ ~100k units.

Totals: ≈ 21–31 PM to 1.0 for the core team, i.e. a duo working full time lands in the 12–18
month range from Phase 0 to EA with a further 9–15 months of EA — in line with genre norms
(StS1, Monster Train 2, 9 Kings).

## 3. Budget (cash, excluding salaries)

| Item | Low | High |
| --- | --- | --- |
| Hardware (GPU 16–32 GB, tablet/pen display, test phones) | $1,200 | $4,000 |
| Software (Spine/Live2D/CSP/Aseprite, optional) | $0 | $700 |
| AI subscriptions (2 people, 24 months) | $1,000 | $9,000 |
| Store fees (Steam ×2 apps, Apple, Google) | $350 | $500 |
| Music & SFX | $3,000 | $15,000 |
| Localisation (8 languages, human review) | $3,000 | $10,000 |
| Legal (two entities, contracts, content/age policy) | $2,000 | $6,000 |
| Age-assurance vendor + adult PSP setup | $500 | $3,000/yr |
| Key art / character sheet insurance commission | $0 | $5,000 |
| Marketing (capsule, trailer editor, events, keys tooling) | $1,000 | $8,000 |
| **Total to 1.0 (ex-salaries)** | **≈ $12k** | **≈ $60k** |

Funding sequence: self-fund Phase 0–2; after the demo, either (a) stay independent, (b) take a
no-recoup publisher deal (65/35 benchmark) for marketing/porting, or (c) Kickstarter if the
community is already there (2025 average successful campaign: $58k). Avoid advances with
full-stop recoupment (37% of 2026 deals).

## 4. KPIs by phase

| Phase | KPI | Target |
| --- | --- | --- |
| 0 | Sim throughput | ≥ 1,000 games/min headless |
| 1 | Playtest "one more run" | ≥ 70% |
| 1 | Steam page visit→wishlist | ≥ 20% first week |
| 2 | Wishlists post-Next Fest | ≥ 10–15k |
| 2 | Demo median session | ≥ 25 min |
| 3 | EA review score / crash-free | ≥ 85% / ≥ 99.5% |
| 3 | Archetype diversity (sim + telemetry) | ≥ 3 winning archetypes/character |
| 4 | 1.0 review score | ≥ 90% |
| 4 | Units | ≥ 50k (mobile gate), ≥ 100k (console gate) |
| Art | Milestones M-A…M-F | On schedule with phases |
| Art | Provenance coverage | 100% of shipped assets logged |

## 5. Risk register

| Risk | Likelihood | Impact | Mitigation | Trigger → action |
| --- | --- | --- | --- | --- |
| Discoverability in a saturated genre | High | High | One-line hook, committed style, demo-first, CJK at EA, weekly process content | < 5k wishlists before Next Fest → delay fest, run a hook/capsule A/B, reconsider positioning |
| Adult revenue channel loss (processor/bank) | Medium–High | Medium (by design) | Cosmetic-only; separate entity/bank; excluded themes; multiple channels; never promoted on Steam | Channel loss → drop to SFW-only without product change |
| Art quality below bar / "AI look" | Medium | High | Learning roadmap gates; style LoRA from own work; repaint policy; faces/hands human-finished; commission key art if M-D missed | M-D missed → commission; narrow scope of illustrated assets |
| Scope creep | High | High | Content budgets per phase; vertical-slice gate; agents for breadth not depth | Phase overrun > 30% → cut a character, not polish |
| Balance disasters at EA | Medium | Medium | Sim harness, exploit search, bandit patches | Exploit on Reddit → hotfix within 48h via flag |
| Godot platform gaps (console, some mobile SDKs) | Low–Medium | Medium | Premium model needs no ad/analytics SDKs; console via partner | — |
| Agent-generated regressions | Medium | Medium | Tests + sim + MCP screenshot in definition of done; small tasks; review | Flaky scene → validation hooks; reduce rung |
| Regulatory change (UK/US age laws, EU AI Act) | Medium | Medium | Vendor-based age assurance; geo-controls; metadata marking; provenance | New law → config/geo change, not redesign |
| Burnout (learning art + shipping) | Medium | High | Fixed weekly rhythm; art practice is scheduled, not squeezed; duo rather than solo | Two missed weeks → re-plan scope |
| Key-person dependency | High (solo) | High | Documentation, recipes, specs; everything in repo | — |

## 6. Decision log template

Keep `docs/decisions/NNNN-title.md` (ADR style) for: engine, language split, animation tool,
model base, pricing, adult-tier go/no-go (decided at the end of Phase 2 with legal review), mobile
go/no-go (Phase 5 gate).

## 7. First 30 days (concrete)

1. Write the one-line hook, three competitor one-liners, and the sub-style reference board
   (10 images, 3 artists).
2. Set up the repo skeleton, deterministic core with 20 cards, CI with nightly sim.
3. Install Godot 4.6, a skills pack, Fennara or godot-mcp; write `AGENTS.md`.
4. Install Krita + AI Diffusion + ComfyUI (Illustrious base, your first style preset), Krita MCP,
   Blender MCP; write recipe R-CARD-01 by hand; log provenance from day one.
5. Start Drawabox Lesson 0–1 and daily gestures; buy a tablet.
6. Draft the excluded-themes policy and the SFW/suggestive/adult tiering; book a lawyer consult.
7. Register the studio name/domain; set up the mailing list and the dev-log channel; post the
   first "programmer learns to draw for his game" entry.

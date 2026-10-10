# Anime-Style Roguelike Deckbuilder: Development, Market and AI-Augmented Production Plan (2026–2029)

## Executive Summary

**Core Recommendation.** Proceed — on disciplined, capital-light terms. Build an anime-styled, strictly SFW-core roguelike deckbuilder in Godot 4.x with a 1–3 person team led part-time by a senior CS/ML engineer, targeting Steam Early Access in 2028–2029 at $19.99 ($24.99 at 1.0); adult cosmetics ship only as a separately reviewed DLC or off-platform patch, and the SFW mobile port waits until the PC brand exists.[^2^][^16^][^3^] The genre is at record demand yet structurally bimodal — revenue flows to differentiated titles while the median entrant earns ~$15k — so entry is rational only behind an uncopiable differentiator, which this team holds.[^47^][^3^][^35^][^36^] Cash is capped at $8–25k; the genre's biggest hits were all built by one-to-two-person teams over 2.5–3+ years.[^1^][^16^][^23^]
<!-- src: dim04 ^2^ ; dim09 ^16^ ; dim01 ^3^ ^47^ ^35^ ^36^ ; dim10 ^1^ ^16^ ^23^ -->

**Key Numbers.**
- Demand: ~$400M roguelike Steam gross 2025 (+80% YoY); StS2 — 7.1M copies / $141.7M in four months.[^47^][^3^]
- Supply: ~314 deckbuilder releases in 2026 (+93% YoY); median title ~52 reviews; 7.8% reach 1,000 reviews.[^35^][^36^]
- Success band: $4–15M lifetime for hooked small-team titles (Wildfrost ~$4.1M, Monster Train 2 ~$9.8M, Karryn's Prison ~$6.5M); base case $1–5M.[^13^][^9^][^43^]
- Pricing: $15–19.99 hits 1,000-review status at 22.7% vs 1.4% at $5–9.99; $19.99 at EA, $24.99 at 1.0, 10–15% launch discount.[^36^][^5^]
- Cost: Scenario A — $8–25k cash over 36–48 months, day job retained; Scenario B's true $85–160k needs 9,000–17,000 copies to break even (~8.5% of 2025 releases reached that tier).[^28^][^65^]
- Audience: Simplified Chinese drove ~30% of StS1 sales — zh-Hans is the highest-ROI localization.[^4^]
<!-- src: dim01 ^47^ ^3^ ^35^ ^36^ ^13^ ^9^ ^43^ ; dim09 ^5^ ; dim10 ^28^ ^65^ ^4^ -->

**The Three Strategic Bets.**
*1. ML-as-hook.* Every documented breakout carried a one-sentence mechanical hook; anime styling alone caps near $1M (Touhou: Lost Branch of Legend, ~$970k).[^39^][^30^] The team's hook is uncopiable without the same skill stack: a game visibly balanced by evolutionary search over millions of simulated runs, plus a player-facing run coach — XGBoost already predicts StS run outcomes at 72.9% vs a 61% baseline.([dim08, E3.3]) The simulator doubles as armor against the genre's #1 Early Access failure mode — balance backlash: even MegaCrit was review-bombed over one patch.([dim08, E1.6])
<!-- src: dim01 ^39^ ^30^ ; dim08 ^E3.3^ ^E1.6^ -->

*2. Dual-build content architecture.* Steam bars post-release NSFW updates (separately reviewed DLC only) and mobile permits no adult tier, so the SFW/NSFW split is a week-one engineering requirement: a content-gated cosmetic layer with feature flags, from which the mobile SFW SKU falls out as a build variant.[^16^] Revenue is redundant by design — processor-safe SFW Steam premium as the engine, adult cosmetics on pressure-tested channels: the Karryn's Prison model (~$6.5M on Steam alone, with a four-year dual-storefront DLC tail).[^43^][^44^]
<!-- src: dim09 ^16^ ; dim01 ^43^ ^44^ -->

*3. Artist-in-the-loop pipeline.* Competent anime illustration takes ~700–800 hours (12–24 months at 1 h/day), matching the pre-EA window; StS shipped with placeholder art, so the lead self-draws in-game assets while 2–5 key-art pieces are commissioned.[^32^][^49^] The legally safest workflow — human thumbnail and lineart, AI assist on the artist's own lines, mandatory overpaint, retained provenance — is also the fastest skill-builder; with *Thaler* cert denied, undocumented AI output is uncopyrightable.[^34^][^44^] Coding AI runs aggressive-but-gated (agents implement human-designed systems against human tests), reflecting evidence from −19% (METR RCT) to +21–56% (vendor studies).[^1^][^3^]
<!-- src: dim07 ^32^ ^49^ ; dim06 ^34^ ^44^ ; dim05 ^1^ ^3^ -->

**Go/No-Go Discipline.** Spending never scales ahead of validated demand. Gate 1 (Phase 1): 1,000 wishlists within 90 days of page + demo — the cheap test that the hook is real. Gate 2 (post-Next Fest): 5,000–8,000 wishlists; below 5,000, reposition — do not launch (Bramble Royale: 4,117 wishlists, $8,049 week one, no hook).[^30^] At the empirical 11–15% (0.11–0.15×) week-1 conversion, 7,000–10,000 wishlists yield ~770–1,500 week-1 sales.[^25^][^27^] Gate 3: full-time conversion only after Gate 2 plus 18 months of runway. Gate 4 (post-EA): adult DLC only after sustained ≥85% review sentiment; mobile only after 1.0 and proven PC revenue.[^5^][^6^]
<!-- src: dim10 ^30^ ^5^ ^6^ ; dim09 ^25^ ^27^ -->

# 1. Market Analysis and Genre Landscape

**Verdict first: the market justifies the investment — conditionally.** Roguelike deckbuilders are in the strongest demand window in the genre's history, with Steam gross revenue up roughly 80% year over year and a tentpole sequel that has expanded, rather than absorbed, the audience. The same window, however, is attracting supply faster than demand: more than 300 deckbuilders will ship on Steam in 2026 alone, and the genre's median outcome is a few dozen reviews. This chapter sizes the opportunity, benchmarks the titles that prove what a 1–3 person team can earn, identifies the launch window, and establishes the pricing and monetization norms the plan must respect. The conclusion that frames every downstream chapter: the revenue pool is real and growing, but it flows to differentiated titles — undifferentiated entry fails.

## 1.1 Genre Size and Trajectory

### 1.1.1 Measured growth: ~$400M Steam gross in 2025, up 80% year over year, on a structurally expanding indie market

The genre's ceiling has reset upward, and the growth is measured, not projected. Roguelikes generated approximately $400M in Steam gross revenue in 2025 — up 80% on 2024 — and by May 2026 were pacing toward ~$500M for the year.[^3^][^47^] The single largest driver is Slay the Spire 2, which sold ~3.3 million copies in its first week after its March 5, 2026 Early Access launch and reached 7.1M Steam copies / $141.7M gross within four months, peaking at 574,638 concurrent players — the biggest roguelike launch in Steam history.[^3^][^1^] These figures converge across multiple independent trackers (Alinea Analytics, Sensor Tower, developer announcements) and can be treated as fact rather than forecast; note they are Steam-only, excluding mobile and console.
<!-- src: dim01 ^3^ ^47^ ^1^ -->

The structural backdrop supports a multi-year build. The broader indie games market was sized at $4.85B in 2025 and is forecast to reach $10.83B by 2031 at a 14.32% CAGR, with premium one-off purchases retaining 60.1% of indie revenue and APAC accounting for 44.4% — both directly favorable to a premium-priced, anime-styled PC title.[^51^] Independently, Alinea estimates self-published indies took ~25% of Steam's 2025 revenue.[^38^] The planning implication: a 2028–2029 release does not bet on a fad that must survive; it bets on a segment whose growth is observable today and structurally supported for the duration of the project.
<!-- src: dim01 ^51^ ^38^ -->

### 1.1.2 Supply is exploding faster than demand: 314 releases in 2026 against a ~52-review median

Supply is growing faster than demand, and that asymmetry defines the project's central market risk. Roguelike Deckbuilder releases on Steam went 88 (2023) → 158 (2024) → 225 (2025) → ~314 in 2026 year-to-date, up ~93% versus the same weeks of 2025, with ~905 further unreleased store pages already tagged — 62 of them dated within the next 90 days.[^35^][^36^] The median 2024–2025 deckbuilder reached only ~52 reviews (roughly $15k gross by standard review-multiplier rules of thumb), and marketing analysts are documenting real audience fatigue: GameDiscoverCo reports the tag's average hype score for unreleased games declining year over year, with players openly skipping "another Slay the Spire clone."[^36^][^39^][^40^]
<!-- src: dim01 ^35^ ^36^ ^39^ ^40^ -->

| Metric (Roguelike Deckbuilder tag, Steam) | Value | Context / comparison |
|---|---|---|
| Releases 2023 → 2026 | 88 → 158 → 225 → ~314 (+93% YoY) [^35^] | Supply roughly doubling yearly post-StS2 announcement |
| Cumulative tagged games / unreleased pages | ~922 / ~905 [^35^][^36^] | Pipeline implies continued flood into 2027 |
| Median reviews per title (Jan 2024–Jun 2025 cohort) | ~52 vs 11 platform-wide [^36^] | Above-average genre, but modest absolute outcome (~$15k gross rule of thumb) |
| Titles reaching 1,000 reviews (2024–H1 2025 cohort) | 7.8% vs 4.2% all-Steam (1.9×) [^36^] | 1,000 reviews ≈ ~$150k gross |
| Independent hit-rate check (2025 releases) | 5.1% (11 of 212) vs 2.99% platform-wide [^37^] | Above puzzle (0.34%) and 2D platformer (0.18%); below open-world survival craft (20.8%) |
| Unreleased-game hype score trend | Down YoY (Apr 2025) [^39^] | ~1 deckbuilder shipped every 41 hours in 2025 [^40^] |

Two conclusions coexist in this table, and both must shape the plan. First, deckbuilders structurally over-perform: a 1.9× platform hit rate and a 5.1% independent corroboration place the genre among Steam's strongest niches for small teams — the audience exists and buys. Second, the median outcome is commercially irrelevant: ~52 reviews means the average entrant earns less than a month of a senior engineer's salary. The divergence between the 7.8% hit rate and the ~52-review median is the single most important statistic in this chapter: outcomes in this genre are bimodal, and the variable that separates the modes is not polish or budget but visible differentiation. Every documented breakout — Balatro (poker), Inscryption (meta-horror), Monster Train (vertical lanes), Cobalt Core (single-axis tactics) — carried a one-sentence mechanical hook.[^39^] The genre rewards novelty and punishes imitation, which is precisely the constraint Chapter 2 addresses.
<!-- src: dim01 ^35^ ^36^ ^37^ ^39^ ^40^ -->

## 1.2 Comparable Title Performance

### 1.2.1 The top tier: Slay the Spire, Balatro, and Monster Train bracket the realistic best case

The genre's top tier is dominated by small teams, and their results bracket the realistic best case. Slay the Spire 1 — built by two people — has sold well over 10M copies lifetime across platforms (~5.5M units / ~$83M gross Steam-only by tracker estimate, medium confidence).[^5^][^6^] Balatro — built solo in ~2.5 years — passed 7M units by October 2025, with its mobile port alone grossing $21.3M from 3.1M downloads in 2025.[^10^][^3^][^11^] Monster Train 1 exceeded 1.5M copies lifetime; its 2025 sequel reached ~525k Steam copies / ~$9.8M gross by May 2026.[^7^][^3^][^9^] StS2's 7.1M copies / $141.7M in four months sits above all of these as the genre's new ceiling.[^3^]

| Title | Team size | Dev time | Copies | Gross revenue | Price | Engine |
|---|---|---|---|---|---|---|
| Slay the Spire 1 (2019) | 2 [^1^] | ~2 yrs pre-EA + 14 mo EA [^1^] | >10M lifetime (all platforms) [^5^] | ~$83M Steam est. [^6^] | $24.99 | libGDX [^1^] |
| Slay the Spire 2 (2026, EA) | Small studio (MegaCrit) | ~4 yrs incl. engine pivot [^6^] | 7.1M in 4 mo [^3^] | $141.7M in 4 mo [^3^] | $24.99 EA [^3^] | Godot (after libGDX→Unity pivot) [^2^] |
| Balatro (2024) | 1 [^9^] | 2.5 yrs (part-time origin) [^10^] | 7M+ [^3^] | n/d; mobile alone $21.3M [^11^] | $14.99 | LÖVE/Lua [^7^] |
| Monster Train 1 (2020) | ~19-person studio [^15^] | n/d | >1.5M lifetime [^7^] | ~$5.7–8.7M Steam net est. [^8^] | $24.99 | Unity [^3^] |
| Monster Train 2 (2025) | ~19-person studio [^15^] | n/d | ~525k Steam [^3^] | ~$9.8M Steam [^9^] | $24.99 | Unity |
| Library of Ruina (2021) | ~20 (incl. 4 illustrators) [^22^] | n/d | ~840–986k Steam est. [^28^][^29^] | ~$13.7–15.1M est. [^28^][^29^] | $29.99 | n/d |
| Wildfrost (2023) | 2 + publisher [^16^] | ~2.5–3 yrs [^16^] | ~266k Steam est. [^13^] | ~$4.1M est. [^13^] | $19.99 | n/d |
| Karryn's Prison (2021, adult) | Small (Remtairy) | 4+ yr DLC tail [^44^] | ~264k Steam est. [^43^] | ~$5.9M (+$0.65M DLC) est. [^43^] | $29.99 | n/d |

*Sources: sales and revenue figures per research brief dim01 [^3^][^5^][^13^][^43^]; team size and development time per dim10 [^1^][^9^][^16^][^22^]; engines per dim04 [^1^][^2^][^7^]. "Est." marks third-party tracker estimates; treat as ±50%.*
<!-- src: dim01 ^3^ ^5^ ^6^ ^7^ ^8^ ^9^ ^10^ ^11^ ^13^ ^28^ ^29^ ^43^ ^44^ ; dim10 ^1^ ^9^ ^10^ ^15^ ^16^ ^22^ ; dim04 ^1^ ^2^ ^3^ ^7^ -->

Three readings from this table matter for the plan. First, team size does not predict outcome: the two biggest earners were built by one and two people respectively, while the ~19–20-person studios (Shiny Shoe, Project Moon) occupy the single-digit millions — scope discipline and a hook beat headcount in this genre.[^10^][^15^] Second, the realistic planning case is not the $141M ceiling; it is the $4–15M band occupied by Wildfrost, Monster Train 2, Library of Ruina, and Karryn's Prison — titles with strong hooks, competent execution, and 2–4 year horizons. A mid-five-figure to low-seven-figure lifetime gross is the evidence-based success range for a differentiated 1–3 person entry, and even that requires beating a ~52-review median. Third, engines are a solved problem: the genre's flagships shipped on libGDX, LÖVE, Unity, and Godot, so engine choice is an execution detail (Chapter 5), not a market variable. Note that several revenue cells rest on tracker models (Boxleiter/review-multiplier); where publishers disclose, figures are marked accordingly.
<!-- src: dim01 ^3^ ^5^ ^13^ ^28^ ^43^ ; dim10 ^10^ ^15^ -->

![Comparable-title lifetime gross revenue — roguelike deckbuilders, 2021–2026](images/chart_sec01_comparable_revenue.png)

*Source: Steam gross revenue estimates, Alinea Analytics / Sensor Tower data via research brief dim01 [^3^][^5^]*

The chart makes the revenue distribution concrete: two outliers above $80M, a working band of $4–15M, and a long tail below $3M (Cobalt Core ~$1.65M, Astrea ~$1.2–4.8M depending on tracker).[^19^][^20^][^21^][^22^] Critically, the $4–15M band is attainable without breakout virality — Monster Train 2 and Library of Ruina reached it on ~525k and ~900k copies at $24.99–29.99 price points — but no title entered it without a distinct mechanical identity. The plan should model the base case at the bottom of this band (~$1–5M gross, the mid tier documented across Cobalt Core, Astrea, Roguebook, and Tainted Grail: Conquest[^19^][^21^][^23^][^25^]) and treat anything above as upside contingent on differentiation landing.
<!-- src: dim01 ^19^ ^20^ ^21^ ^22^ ^23^ ^25^ -->

### 1.2.2 The anime-relevant tier: Chrono Ark and Library of Ruina validate the corridor, with a $1–5M mid tier below

Anime styling is a proven asset in this exact subgenre, not a gamble — but it amplifies rather than replaces a hook. Chrono Ark, the closest existing comparable (anime party-based roguelike deckbuilder, 1.0 in May 2024 after ~4.5 years of Early Access, $24.99), holds ~12,500 Steam reviews at 90.6% positive — and roughly 80% of its review base is non-English: 6,023 Simplified Chinese, 1,722 Korean, 609 Traditional Chinese, and 547 Japanese reviews versus 2,311 English.[^26^][^27^] Its gross-revenue estimates diverge widely across trackers (~$1.1M to ~$14M); a review-count-implied range of ~$3–8M is the defensible reading, and even the low end validates the audience.[^26^] Library of Ruina, a dark-anime card battler from ProjectMoon, grossed ~$13.7–15.1M on Steam (two trackers converging) and sustained ~1,600 concurrent players five years post-launch.[^28^][^29^] Broader context: anime titles are crossing onto Steam at scale — Umamusume: Pretty Derby peaked above 50,000 concurrents on its 2025 global Steam launch — meaning anime aesthetics on PC are now mainstream, not niche.[^31^]
<!-- src: dim01 ^26^ ^27^ ^28^ ^29^ ^31^ ; dim10 ^23^ -->

The counterweight is Touhou: Lost Branch of Legend, an anime fan-IP deckbuilder reviewers call "mechanically superior to Slay the Spire" that sits at ~1,970 reviews and ~$970k estimated — quality alone capped it at solid six figures.[^30^][^19^] The direct implication for this project: anime art opens the highest-ROI audience corridor in the genre (CN/KR/JP, where Simplified Chinese alone drove ~30% of StS1's sales[^4^]), so zh-Hans/KO/JA localization belongs in the plan from EA day one; but art direction is a multiplier on a mechanical hook, not a substitute for one.
<!-- src: dim01 ^30^ ^19^ ; dim10 ^4^ -->

### 1.2.3 The adult-adjacent tier: Karryn's Prison proves the severable-layer model on a ~$200–250M Steam sector

The SFW-base-plus-adult-cosmetics business shape is validated by a directly analogous title — treat this tier as a margin-enhancing layer, not the core business. Karryn's Prison, an adult RPG with card-like tactical combat priced at $29.99, has grossed ~$5.9M / 264k units on Steam (~$6.55M including DLC), holds 96% positive across ~4,500 reviews, carries a 4.75/5 average from 19,500+ DLsite ratings, and was still shipping updates four years post-launch — proof that a premium-priced, systems-heavy game with adult content can sustain a multi-year DLC tail across two storefronts.[^43^][^44^] Sector context: Steam's adult segment is estimated at ~$200–250M in annual gross across 1,210+ Adult Only releases in 2025 (~10% of all new releases), with even mediocre adult titles clearing a sales floor that mediocre mainstream indies do not — note this sizing comes from a single niche aggregator and should be treated as medium-confidence directional data.[^41^] Off-Steam, DLsite's parent group reported ¥35.4B (~$230–320M) revenue in FY2021 with 24 consecutive years of growth and 10M+ registered users — a mainstream-scale parallel channel for adult content.[^42^]
<!-- src: dim01 ^43^ ^44^ ^41^ ^42^ -->

For this project the numbers support a specific architecture, not a pivot: keep the Steam base game strictly SFW for full algorithmic visibility, and monetize adult cosmetics as a separately reviewed DLC or off-platform offering on the DLsite pattern. The adult layer's realistic contribution at the documented 8–21% roguelike DLC attach band (Section 1.4.2) is meaningful margin for a 1–3 person team — but the base game must be designed to succeed without it, because payment-processor pressure on adult content is a live and recurring platform risk (detailed in Chapters 3–4).
<!-- src: dim01 ^43^ ^41^ ^42^ -->

## 1.3 Demand Windows and Forecasts

### 1.3.1 Forecasts diverge on magnitude (6–14% CAGR) but agree on structural growth

Third-party forecasts disagree on magnitude and agree on direction — so plan on direction, not magnitude. Roguelike-market estimates range from QYResearch's conservative $1.07B (2024) → $1.53B (2030) at 6.1% CAGR to MarketIntelo's $5.27B by 2033 at 13.2% CAGR, with Dataintelo and others in between; these reports use inconsistent genre definitions and largely predate StS2.[^48^][^49^][^50^] The honest synthesis: structural growth is agreed, the specific CAGR is not load-bearing, and the more reliable near-term signal is the observed one — Alinea's measured +80% YoY Steam gross for 2025 and the ~$500M 2026 pace.[^3^] APAC is the largest regional segment (~44% share) and PC the largest platform segment (~52%) across these reports, which independently reinforces the desktop-first, APAC-localized positioning.[^48^]
<!-- src: dim01 ^48^ ^49^ ^50^ ^3^ -->

### 1.3.2 The StS2 halo is lifting all deckbuilders — and attracting AAA attention

The genre's tentpole is expanding the audience rather than cannibalizing it — a rising tide, for now. After StS2's March 2026 launch, Monster Train 2's daily players stabilized at 5,000–9,000 with ~66% of its Steam players also owning StS2; its February 2026 DLC hit a >21% attach rate, and four 2026 roguelike DLCs each passed 100k copies.[^3^] Sensor Tower's 2026 Action & Strategy report flags "Indie Deckbuilders Break Out" — citing high-double-digit growth multiple years running — and openly speculates deckbuilders are the next indie genre to attract AAA attention.[^47^] Two implications follow. Near-term, any deckbuilder launching into the current window enjoys a genre-curious audience with demonstrated cross-buying behavior. Longer-term, AAA entry would raise the polish and marketing bar; the defensible territory for a 1–3 person team is mechanical novelty plus a distinctive aesthetic niche, not production value.
<!-- src: dim01 ^3^ ^47^ -->

### 1.3.3 The 2028–2029 Early Access window is open, but the differentiation bar is rising

A 1–3 person team starting in late 2026 realistically ships Early Access in 2028–2029, and the evidence says that window is open — with a higher bar. Timeline benchmarks: StS1 took ~2 years pre-EA plus 14 months of EA for a 2-person team; Balatro took 2.5 years solo (part-time origin); Wildfrost took ~2.5–3 years for a duo; a 3-person team can compress to 15–18 months.[^1^][^10^][^16^] Cross-referencing those timelines against the market data above yields a "post-StS2 halo, pre-saturation" window: demand indicators (Section 1.1) remain inside the growth phase through the end of the decade, while supply (314 releases in 2026, ~905 pages queued) keeps rising faster.[^35^][^3^] The cautionary data point is Bramble Royale (2025): a proven deckbuilder developer with a prior $1.1M-franchise launched with no marketable hook and grossed $8,049 in week one — pedigree and quality did not rescue an undifferentiated entry.[^30^] The practical consequence: do not compress scope to rush the window. Lock the differentiating hook and art pipeline early, and buy back calendar time through tooling (the simulator-driven balance workflow detailed in later chapters) rather than through content cuts.
<!-- src: dim10 ^1^ ^10^ ^16^ ^30^ ; dim01 ^35^ ^3^ -->

## 1.4 Pricing and Monetization Norms

### 1.4.1 The $15–19.99 band dramatically outperforms cheaper pricing; $24.99 is validated at scale

Pricing is a positioning decision in this genre, and the data is unambiguous: cheap signals shovelware. Of the deckbuilders released January 2024–June 2025, those priced $15–19.99 reached 1,000-review status at a 22.7% rate — sixteen times the 1.4% rate of the $5–9.99 band.[^36^] The genre's entire top tier anchors at $14.99–29.99, and StS2 validated $24.99 Early Access at seven-figure unit scale.[^3^]

| Price band | 1,000-review hit rate | Evidence anchors | Read-through for this project |
|---|---|---|---|
| $5–9.99 | 1.4% [^36^] | Associated with low-content shovelware perception | Avoid — underpricing correlates with failure, not volume |
| $10–14.99 | n/d (band not isolated in source) | Balatro $14.99 — 7M+ units [^10^][^3^] | Floor for a content-complete indie deckbuilder |
| $15–19.99 | 22.7% [^36^] | Wildfrost $19.99, Cobalt Core $19.99, genre sweet spot [^13^][^20^] | **Target band for EA launch** — highest measured hit rate |
| $20–24.99 | n/d | StS2 $24.99 EA (7.1M copies) [^3^]; MT2 $24.99 (525k) [^3^][^9^]; Chrono Ark / Astrea $24.99 [^26^][^21^] | Justified at 1.0 or if content depth demonstrably exceeds genre median |
| $25–29.99 | n/d | Library of Ruina $29.99 (~$14M) [^28^]; Karryn's Prison $29.99 (~$6.5M) [^43^] | Reserved for high-content or adult-positioned SKUs |
| Mobile premium (reference) | — | Balatro mobile $21.3M from 3.1M downloads (2025) [^11^]; ~750 premium mobile releases, +77% YoY [^11^] | Post-PC port at $4.99–9.99, only after PC brand exists |

The decision rule this table supports: launch EA at $19.99 (center of the proven 22.7% band), with a 10–15% launch discount for momentum, and hold $24.99 in reserve for 1.0 if content depth warrants it.[^36^][^5^] Three supporting reasons. First, the hit-rate gap (22.7% vs 1.4%) is large enough to swamp any plausible price-elasticity effect from pricing $5 lower. Second, every comparable in the $4M+ revenue band priced at $19.99 or above — no $9.99 title appears anywhere in Section 1.2's performance table. Third, premium pricing protects the adult-cosmetic DLC economics: a $19.99–24.99 base makes a $4.99–9.99 cosmetic DLC feel proportionate, maximizing attach. Underpricing is the one unforced error the data most clearly punishes.
<!-- src: dim01 ^36^ ^3^ ^10^ ^13^ ^20^ ^26^ ^21^ ^28^ ^43^ ^11^ ; dim09 ^5^ -->

### 1.4.2 Post-StS2 DLC attach runs 8–21%+, far above Steam's low-single-digit baseline

Post-launch content monetization is now a proven revenue multiplier in this genre, and it is unusually favorable to small teams. Monster Train 2's "Destiny of the Railforged" DLC ($9.99, February 2026) sold ~112,000 copies (~$890k) against a 525k-copy base — a peak attach rate above 21%, against a Steam-wide DLC baseline in the low single digits; tracked 2026 roguelike DLCs cluster between ~8% (CloverPit, $2.99) and >21%, with price at or below $10 correlating with the best attach.[^1^][^2^] Complementary evidence of unmet cosmetic demand: MegaCrit explicitly refuses microtransactions, yet StS2 players publicly demand paid cosmetics — an appetite no major genre incumbent currently serves.[^3^][^4^] For this project the conclusion is concrete: budget a first content/cosmetic DLC at ≤$10 within 3–6 months of EA launch, and treat the adult cosmetic layer as a second, separately delivered attach product. Scaled to a 50k-copy base, MT2's actual $9.99 DLC price at even a conservative 10% attach yields ~$50k gross per DLC — and its real >21% attach (112k copies ≈ $890k gross) marks the ceiling — material income for a 1–3 person team and the strongest documented argument for the SFW-base-plus-paid-cosmetics architecture.
<!-- src: dim09 ^1^ ^2^ ^3^ ^4^ -->

**Where this leaves the investment decision.** Demand is real, measured, and growing (Section 1.1); the comparable set proves 1–3 person teams reach the genre's top tier (Section 1.2); the 2028–2029 window is open but the differentiation bar rises every quarter (Section 1.3); and pricing plus DLC norms define a monetization envelope the project can hit without inventing anything new (Section 1.4). What the data rules out is the naive entry: an anime-styled StS-like with no mechanical hook lands in the ~52-review median regardless of execution quality. The entire investment case therefore hinges on the differentiation strategy — which is the subject of Chapter 2.

# 2. Product Definition and Differentiation Strategy

**Verdict first: the product is an anime-styled, SFW-core roguelike deckbuilder whose differentiation is not its art but its engineering — a game visibly balanced by evolutionary search over millions of simulated runs, with player-facing run analytics no competitor in the genre offers.** Chapter 1 established the constraint: ~314 deckbuilders ship in 2026, the median title earns ~52 reviews, and every documented breakout carried a one-sentence mechanical hook — anime styling alone is a hook booster, not a hook.[^35^][^36^][^39^] This chapter converts that constraint into a product definition built from the team's own asymmetry: a senior math-optimization and ML background is the one resource the ~314 competing teams, and arguably the genre's incumbents, cannot replicate on demand. The definition rests on two pillars — a severable SFW/adult product architecture, and an ML hook shipped as a feature, not as plumbing — and on an audience position that leads with the Steam-APAC corridor where anime deckbuilders already over-perform.
<!-- src: dim01 ^35^ ^36^ ^39^ -->

## 2.1 Core Product Pillars

### 2.1.1 An anime-styled SFW core deckbuilder with a cosmetic-only, severable adult layer

The adult-content decision is a product-architecture decision, and it must be made in week one, not post-launch. Steam now bars adding NSFW content via post-release updates — new adult content must ship as separately reviewed DLC — and mobile storefronts permit no adult tier at all.[^16^] The consequence is concrete: the game is architected from day one around a **content-gated cosmetic layer** — a modular cosmetic manifest, clean SFW/NSFW asset separation, and feature flags — so that the base game is strictly all-ages, the adult layer is a cosmetic-only DLC or off-platform patch that touches zero gameplay systems, and a SFW mobile build falls out as a build variant rather than a rewrite. Retrofitting this separation into a finished codebase is far costlier than designing it in, and every distribution and monetization chapter downstream (3, 4) depends on it being present.
<!-- src: dim09 ^16^ -->

The business shape this enables is validated, not speculative. Karryn's Prison validates the model — ~$6.5M Steam gross with a four-year dual-storefront DLC tail (§1.2.3).[^43^][^44^] Sector-wide, Steam's adult segment is an estimated ~$200–250M in annual gross with a higher sales floor than mainstream indie (medium-confidence single-source sizing), and DLsite's parent group reported ¥35.4B revenue with 10M+ registered users — a mainstream-scale parallel channel.[^41^][^42^] The design rule follows directly: the base game must be able to succeed with the adult layer deleted entirely, because payment-processor pressure on adult content is a recurring systemic risk; the adult layer is margin on top of a self-sufficient SFW product, never load-bearing revenue. Cosmetic-only scope is deliberate — it monetizes the character art the anime audience already values without contaminating the deckbuilder's balance-critical content with a separate content pipeline.
<!-- src: dim01 ^43^ ^44^ ^41^ ^42^ -->

### 2.1.2 The hook: ML-engineered balance and player-facing run analytics that competitors cannot copy

The one-sentence hook: **"a deckbuilder balanced by evolutionary search over millions of simulated runs — with a post-run coach that shows you exactly where your run was won or lost."** Three reasons make this the right hook. First, the techniques are proven: multi-objective evolutionary balancing of card games has matched or beaten published commercial designs (GECCO 2016), and quality-diversity algorithms such as MAP-Elites generate archives of cards and enemies that are each viable yet occupy distinct playstyle niches — exactly the diversity a deckbuilder's roster needs.([dim08, E1.1])([dim08, E1.4]) Second, the player-facing half reuses a proven UX: win-probability models on Slay the Spire data already reach ~70%+ accuracy, and the chess.com-style eval-bar breakdown is the most successful analytics interface in gaming — transplanting it ("win probability peaked at 78% at floor 22; skipping that shop cost ~9%") creates a feature players will screenshot and share.([dim08, E3.3])([dim08, E5.1]) Third, it answers the genre's most acute live problem: StS2 runs telemetry-driven weekly hand-tuning and *still* fell to 57.8%-mixed reviews over Early Access balance changes — a process that tests every patch against thousands of bot runs before shipping, and publishes the data, is both better balance and better community trust.([dim08, E1.6])[^1^][^7^]
<!-- src: dim08 ^E1.1^ ^E1.4^ ^E3.3^ ^E5.1^ ^E1.6^ ; dim01 ^1^ ; dim10 ^7^ -->

The strategic property that makes this the hook — rather than, say, a novel card mechanic — is **defensibility through the skill stack**. A poker-twist or lane-twist can be cloned by any of the ~314 teams shipping this year; an evolutionary balance pipeline requires a headless simulator running thousands of games per second, search infrastructure, and the ML judgment to operate it — capabilities that take years to assemble and that this team already holds. Marketing the ML itself ("balanced by evolutionary search") converts a backend capability into store-page identity, the same way Balatro marketed poker. The implication for scope: the headless simulator is the project's keystone artifact and must precede content production, because everything else — balance search, regression testing, the run coach, telemetry validation — consumes it (the full feature roadmap is Chapter 8; this chapter fixes only the positioning).
<!-- src: dim01 ^35^ ; dim08 ^E1.1^ ^E1.6^ -->

## 2.2 Audience Positioning

### 2.2.1 Primary audience: the Steam deckbuilder–anime overlap, APAC-weighted with day-one zh-Hans/KO/JA

The primary audience is the intersection of two proven Steam populations, and both are measurable. On the deckbuilder side, StS2's launch expanded the genre audience rather than absorbing it — Monster Train 2's daily players stabilized at 5,000–9,000 post-StS2 with ~66% of its Steam players also owning StS2, demonstrating a cross-buying population of genre-curious players actively looking for the next deckbuilder.[^3^] On the anime side, the evidence is unusually direct: Chrono Ark — the closest existing comparable to this product — holds ~12,500 reviews at 90.6% positive with roughly 80% of its review base in Simplified Chinese, Korean, Traditional Chinese, or Japanese; Library of Ruina grossed ~$13.7–15.1M on dark-anime card combat; and anime titles are now crossing onto Steam at scale (Umamusume peaked above 50,000 concurrents on its 2025 global launch).[^26^][^27^][^28^][^29^][^31^]
<!-- src: dim01 ^3^ ^26^ ^27^ ^28^ ^29^ ^31^ -->

The actionable consequence is a day-one localization commitment: Simplified Chinese, Korean, and Japanese ship at EA launch, not in a post-launch patch. The ROI case is settled — Simplified Chinese alone accounts for ~30% of Slay the Spire's sales, and Chrono Ark's CN/KR/JP review base exceeds its English one by roughly 4:1.[^4^][^26^] Positioning the store page, capsule art, and demo for APAC deckbuilder players is therefore not a regional courtesy but the primary demand engine; the Western deckbuilder core arrives through the genre's normal discovery channels (Next Fest, streamers, the StS2 halo), while the anime styling does its documented work east of that.
<!-- src: dim10 ^4^ ; dim01 ^26^ -->

### 2.2.2 Secondary audiences: the adult indie channel and a post-PC-brand SFW mobile expansion

Two secondary audiences are sequenced behind the primary one, because each requires the base game's brand to exist first. The adult indie audience is reached through the layer architecture of Section 2.1.1: a separately reviewed cosmetic DLC on Steam where Valve's review permits it, off-platform channels — DLsite in particular — where it does not.[^16^][^42^] Karryn's Prison demonstrates this audience pays premium prices and sustains a multi-year tail, but mainstream paid acquisition is closed to adult content, so the SFW base game itself is the discovery engine and the adult layer monetizes the existing fanbase through owned channels.[^43^][^18^] The SFW mobile audience is the final expansion: premium mobile ports work — Balatro took $21.3M from 3.1M mobile downloads in 2025 — but only for titles with an established PC brand, which dictates desktop-first sequencing and makes mobile a 1.0-era build variant of the SFW core, not a launch platform.[^11^] The positioning rule across both: never trade primary-audience clarity for secondary-audience reach — the store page sells an anime deckbuilder with a visible ML identity, full stop.
<!-- src: dim09 ^16^ ^18^ ; dim01 ^42^ ^43^ ^11^ -->

## 2.3 Competitive Positioning Matrix

The product's defensibility is clearest against the five titles that define its competitive frame. No incumbent combines anime styling, an adult option, and any ML capability — and none markets a player-facing analytics feature.

| Title | One-sentence hook | Art style | Adult option | ML features |
|---|---|---|---|---|
| **This game** | Balanced by evolutionary search over millions of simulated runs; post-run coach shows where the run was won ([dim08, E1.1])([dim08, E5.1]) | Anime, SFW core | Cosmetic-only DLC / off-platform patch, severable by architecture [^16^] | Evolutionary balance search + win-probability run coach, player-facing ([dim08, E1.4])([dim08, E3.3]) |
| Slay the Spire 2 | Genre-defining formula + franchise brand | Stylized Western cartoon | None | Telemetry-driven weekly hand-tuning; backend only, no player-facing analytics ([dim08, E1.6]) |
| Balatro | Poker hands as the roguelike engine | Retro CRT psychedelia | None | None documented |
| Monster Train 2 | Vertical three-floor lane defense | Western cartoon fantasy | None | None documented |
| Chrono Ark | Anime party-based RPG deckbuilder | Anime | None | None documented [^26^] |
| Karryn's Prison | Adult-first tactical RPG systems | Anime (adult) | Core content, native (Steam + DLsite dual-list) [^43^][^44^] | None documented |

*Sources: research briefs dim01, dim08, dim09 as indexed; "none documented" reflects absence in researched materials, not a claim of absence.*
<!-- src: dim08 ^E1.1^ ^E5.1^ ^E1.4^ ^E3.3^ ^E1.6^ ; dim09 ^16^ ; dim01 ^26^ ^43^ ^44^ -->

Three readings from this matrix drive the strategy. First, the **hook column is crowded but the ML row is empty**: every incumbent's differentiation is a static card mechanic or a brand, while this game's differentiator is a process that keeps compounding — each balance patch, each published simulation statistic, each run-coach screenshot reinforces an identity competitors cannot claim without rebuilding the team's entire skill stack. Second, the **adult column is bimodal**: incumbents are either strictly SFW or adult-native like Karryn's Prison; the cosmetic-optional middle position is unoccupied precisely because it requires the severable architecture of Section 2.1.1, which most teams will not plan for — that is an opening, and it costs only discipline to hold. Third, the **art column shows anime is necessary but not sufficient**: Chrono Ark occupies anime-SFW deckbuilder territory with a competent but conventional hook, which is why this product must lead with the ML identity and let the anime styling multiply it rather than substitute for it. The positioning statement that survives this analysis: *the analytically engineered deckbuilder — anime presentation, SFW core, optional adult cosmetics — a game that tells you why you lost.* Chapter 3 turns that position into distribution sequencing; Chapter 8 details the ML roadmap that makes the claim true.
<!-- src: dim01 ^26^ ^43^ ^44^ ; dim08 ^E1.1^ ^E1.6^ -->

# 3. Distribution Platform Strategy

Distribution strategy for this project is a risk-architecture decision, not a storefront shopping exercise. The conclusion up front: ship a genuinely SFW premium build on Steam as the primary revenue engine; treat itch.io as a free demo and patch channel only; route all adult content through channels that absorb processor risk (a separately reviewed Steam DLC where accepted, plus DLsite or an adult-specialist publisher); and defer mobile and console to SFW-only SKUs launched after the PC brand exists. Every alternative — dormant NSFW assets inside a Steam build, paid NSFW on itch.io, adult content on mobile, vanilla Stripe/PayPal for direct adult sales — is a documented failure mode as of 2025–2026, not a hypothetical one. The dual-build architecture in §3.4 makes this plan executable from day one rather than retrofitted at launch.

## 3.1 PC Storefront Options

The PC landscape as of late 2026 sorts into three roles: one primary revenue engine (Steam), one funnel channel (itch.io), and adult-risk-absorbing channels (DLsite and the specialist publishers). GOG and Epic are optional SFW supplements.

| Platform | Revenue share (platform cut) | Adult policy (as of Oct 2026) | AI policy | Audience / reach | Risk | Role for this project |
|---|---|---|---|---|---|---|
| **Steam** | 30%; 25% >$10M, 20% >$50M lifetime per game[^7^]; $100/title fee | SFW/mature OK via content survey; Rule 15 (Jul 2025) bans content violating processor standards[^1^]; no post-launch NSFW updates — DLC only, separately reviewed[^4^]; no AO in Early Access[^49^]; no patch links on Steam surfaces[^46^] | AI disclosure mandatory (rewritten Jan 17, 2026); dev tools exempt; live AI adult content absolutely prohibited[^9^][^10^] | ~75% of PC market; adult sector ~$200–250M/yr (2025)[^7^][^49^] | Medium: Rule 15 vagueness, 150+ delistings[^3^]; adult games geolocked in Germany/China[^11^][^12^] | **Primary SFW revenue engine** |
| **itch.io** | Creator-set 0–100% (default 10%) + ~3% processing[^20^][^21^] | NSFW deindexed Jul 24, 2025; free NSFW reindexed Aug 2025; paid NSFW still unreindexed as of mid-2026[^15^][^17^][^18^] | No formal disclosure regime | ~30M monthly visits[^20^] | **High**: Stripe cannot support "sexual gratification" content[^16^] | Free demo host; free patch mirror; direct-link sales only |
| **DLsite (EN/JP)** | ~30% + ~10% overseas withholding (dated 2011 figure; verify)[^36^] | Adult-native R-18 store; AI allowed with labeling (~3/month cap)[^33^] | AI labeling required | Japan's largest doujin store: 500k+ titles, 45k+ circles[^33^] | **Severe but stabilized**: Visa/MC suspended since Apr 2024; survives on JCB/viviON Points[^35^] | Adult-build channel, especially JP audience |
| **JAST / MangaGamer / Denpasoft / FAKKU / Kagura** | Publishing/licensing deals | Adult-native storefronts running the censored-Steam + external-patch playbook[^28^][^29^][^45^] | N/A (publisher handles) | Niche high-intent eroge audience; $14.99–$39.99 norms; Kagura top title ≈$7.8M net[^32^] | Absorbed by publisher | **Best-fit partner route** for the 18+ SKU |
| **Nutaku** | Publishing deal — terms unverified (evidence gap)[^37^] | Adult-native portal; publishes F2P adult titles on Steam (*Ark Re:Code*, Aug 2025)[^37^] | Unverified | Largest adult-games portal (industry consensus) | Absorbed by platform | Backup only after direct term verification |
| **GOG** | ~70/30 (estimated)[^24^] | Curated but publicly anti-censorship: FreedomToBuy (Aug 2025, >1M claims in 24h); championed *Horses*[^22^][^23^] | No special regime | Mid-size DRM-free-loyal audience | Low-Medium: publicly resisted processor pressure[^22^] | Secondary SFW channel |
| **Epic** | 12% (+first $1M/yr free since Jun 2025)[^25^] | **AO and pornography prohibited**; *Horses* banned ~24h pre-launch (Dec 2025)[^25^][^26^] | Follows IARC | Large registered base, weak paid conversion | N/A for adult — hard no | Optional SFW supplement |
| **Humble** | ~25% store cut (keys) | Case-by-case: *Horses* delisted, then reinstated[^27^] | N/A | Bundle/charity audience | Medium | Optional key shop |

<!-- src: dim02 ^1^ ^3^ ^4^ ^7^ ^9^ ^10^ ^11^ ^12^ ^15^ ^16^ ^17^ ^18^ ^20^ ^21^ ^22^ ^23^ ^24^ ^25^ ^26^ ^27^ ^28^ ^29^ ^32^ ^33^ ^35^ ^36^ ^37^ ^45^ ^46^ ^49^ -->

Three actionable readings follow. First, revenue share is a distraction at this scale: itch.io's 0% option and Epic's 12% cut win on paper, but neither addresses the real constraint — distributing the adult layer — and Epic is structurally SFW-only after the *Horses* ban. Second, processor risk, not policy text, is the binding variable: itch.io still cannot sell paid NSFW sixteen months after deindexing, while DLsite has survived over two years on JCB and points — "adult-friendly platform" and "adult-viable payment rails" are different properties and must be scored separately. Third, the specialist publishers are the only channel bundling distribution, payment absorption, and a high-intent audience into one contract; for a 1–3 person team, their share buys out the adult SKU's entire processor exposure.

### 3.1.1 Steam: the primary engine, with a compliance perimeter

Steam holds roughly three-quarters of the PC market, and its adult tier makes it the only mainstream storefront where mature anime content can sell at all.[^7^] Three 2025 changes define the perimeter. Rule 15, added silently in mid-July 2025, prohibits content that "may violate the rules and standards set forth by Steam's payment processors," explicitly targeting "certain kinds of adult only content"; trackers counted 150+ delisted games and DLC.[^1^][^3^] From September 2025, Valve banned post-launch NSFW additions to already-reviewed apps — new explicit material must ship as separately reviewed DLC — and began rejecting Adult Only titles from Early Access entirely.[^4^][^49^] The operative standard sits above Valve: Mastercard's Rule 5.12.7 prohibits transactions "patently offensive and lacking serious artistic value," communicated opaquely through acquirers rather than from the card networks themselves.[^38^][^39^]

<!-- src: dim02 ^1^ ^3^ ^4^ ^7^ ^38^ ^39^ ^49^ -->

Three consequences follow. (1) The Steam build must be *genuinely* SFW: the Mature Content Survey obliges disclosure of all adult content in uploaded builds "even if it's not accessible," so shipping dormant NSFW assets for an external patch to unlock is the highest-risk pattern available in 2026.[^6^] (2) Any on-Steam adult revenue flows through a paid, separately reviewed DLC — never a free post-launch update. (3) AI-assisted art requires store-page disclosure under the January 2026 rewritten rules (code helpers exempt; live-generated adult AI content banned absolutely); with ~1 in 5 new 2025 releases carrying the tag, stigma is low but some players filter it.[^9^][^10^] An AO-flagged app also loses Germany and China automatically — one more reason the base build stays clean.[^11^][^12^]

<!-- src: dim02 ^6^ ^9^ ^10^ ^11^ ^12^ -->

### 3.1.2 itch.io: funnel channel, not a store

itch.io's economics remain the industry's most generous — creator-set 0–100% share, no publishing fee[^20^][^21^] — but its NSFW capacity was destroyed in July 2025 and only partially recovered. After Collective Shout's campaign reached PayPal, Visa, Mastercard, and Stripe, itch.io deindexed over 20,000 adult pages on July 24, 2025; free NSFW was reindexed a week later under a "No Payments" requirement, while Stripe stated it cannot support "content designed for sexual gratification" due to banking-partner restrictions.[^15^][^16^][^17^] Paid NSFW re-indexing remained unresolved as of mid-2026: direct links to deindexed pages work, but discoverability is gone.[^18^][^19^] Decision: itch.io hosts the free SFW demo and patch mirrors and serves direct-link sales; no paid NSFW revenue is planned through it until re-indexing is officially restored.

<!-- src: dim02 ^15^ ^16^ ^17^ ^18^ ^19^ ^20^ ^21^ -->

### 3.1.3 Adult specialists: risk-absorbing channels with proven ceilings

DLsite is simultaneously the strongest cautionary tale and the strongest survival case here. It is Japan's largest doujin store (500,000+ titles) with free self-serve registration for overseas creators — but Visa, Mastercard, and American Express have been suspended since April 2024, and the platform survives on JCB, viviON Points, and its own co-branded card (January 2026).[^33^][^34^][^35^] Practical read: DLsite English is a viable adult-build storefront carrying a payment-friction tax on Western conversion; treat the cited ~30% + ~10% overseas withholding fee as a dated figure to verify before signing.[^36^]

<!-- src: dim02 ^33^ ^34^ ^35^ ^36^ -->

The publisher hybrids — JAST USA, MangaGamer, Denpasoft (Sekai Project's adult imprint), FAKKU, Kagura Games — are not open marketplaces; access runs through licensing or publishing deals.[^28^][^29^][^30^] Their value is that they already execute this chapter's playbook: censored all-ages builds on Steam, uncensored DRM-free builds on their own stores, external patch restoration, at $14.99–$39.99 price points.[^31^][^45^] The ceiling is proven: Kagura's catalog shows top titles netting an estimated ~$7.8M (*Summer Memories*), $3.3M (*Winter Memories*), $2.4M (*Living With Sister*) through exactly this model.[^32^] Nutaku, the best-known adult portal, now publishes F2P adult titles on Steam as top-of-funnel (*Ark Re:Code*, August 2025), but its developer terms could not be independently verified — an evidence gap to close before relying on it.[^37^]

<!-- src: dim02 ^28^ ^29^ ^30^ ^31^ ^32^ ^37^ ^45^ -->

### 3.1.4 GOG, Epic, Humble: supplements, not strategy

GOG earns a place on the SFW launch list: its August 2025 FreedomToBuy campaign (>1M free NSFW claims in 24 hours) and its public defense of *Horses* mark it as the one mainstream storefront actively resisting processor pressure, at roughly 70/30, DRM-free.[^22^][^23^][^24^] Epic is SFW-only by policy — AO and pornography are prohibited outright, demonstrated when it banned *Horses* ~24 hours before launch in December 2025 despite the developer's PEGI 18/ESRB M — so its 88/12 split is irrelevant to the adult question.[^25^][^26^] Humble's case-by-case posture (*Horses* delisted for review, then reinstated) makes it an opportunistic key shop.[^27^] Implication: add GOG at SFW launch if curation accepts the title; treat Epic and Humble as opportunistic only.

<!-- src: dim02 ^22^ ^23^ ^24^ ^25^ ^26^ ^27^ -->

## 3.2 Mobile and Console Path

Mobile and console are SFW-only territory with no adult tier anywhere, and both follow the PC launch rather than accompany it. The sequencing is not only about content policy: PC/console revenue grew double digits in 2025 while mobile IAP was flat at $82B (+1%), and staggered PC→console ports capture far fewer launch-window players (11% of first-three-month players versus 39% for simultaneous launches) — ports should land while PC momentum persists, but only once a brand exists to port.[^22^]

<!-- src: dim03 ^22^ -->

### 3.2.1 App stores have no adult tier — and enforcement is retroactive

Google Play bans anything "intended to be sexually gratifying" and explicitly names "depictions, animations or illustrations of… sexually suggestive poses" — anime art is covered by the letter of the policy, with no 18+ lane analogous to Steam's adult section.[^1^] Apple guideline 1.1.4 bans "overtly sexual or pornographic material" (360 rejections/removals under that clause in Apple's 2025 transparency report), and store metadata must be appropriate to a 4+ rating regardless of the app's own rating.[^2^] Precedents define the real risk: Apple removed SpicyChat in August 2025 under 1.1.4, effectively permanently;[^3^] and the gacha RPG Twinkle Star Knights had an August 2025 update rejected over character art — including art unchanged since its 2023 launch — ultimately shipping with un-cleared characters as black silhouettes. Anime art receives heightened, *retroactive* scrutiny on iOS.[^4^]

<!-- src: dim03 ^1^ ^2^ ^3^ ^4^ -->

The sharpest warning is Google Play's removal of Doki Doki Literature Club in April 2026: four months after a clean Android launch, with a correct Mature 17+ IARC rating and explicit content warnings, Google delisted it for "depiction of sensitive themes" while the same content remained live on iOS, Switch, PlayStation, Xbox, and Steam.[^5^] Correct ratings do not protect a listing, enforcement can arrive post-launch, and Google Play — not Apple — was the strictest storefront in that case. Implication: no adult content, no suggestive cosmetics, no suggestive metadata on any mobile SKU, ever.

<!-- src: dim03 ^5^ -->

### 3.2.2 The mobile SKU: fully SFW premium, $4.99–$9.99, post-PC

The correct mobile play is a clean premium port in the Balatro pattern: a $9.99 deckbuilder with no IAP or ads that grossed ~$1M in its first mobile week (September 2024) and ~$21.3M lifetime by mid-2026.[^19^] That is the ceiling, not the plan — the entire PC/console→mobile premium-port segment was only ~$15M in 2025 (23 ports, up from 7 in 2024), and pricing guidance caps premium mobile at $9.99, with anything over $4.99 needing to look exceptional.[^20^] Store economics favor a small team: Google Play takes 15% on the first $1M/year (plus a ~5% billing fee rolling out June–September 2026) and Apple 15% under the Small Business Program — roughly 85% net on both.[^21^] Decision: a fully SFW premium SKU at $4.99–$9.99, six to twelve months after PC launch, as a revenue tail and wishlist funnel — never the adult-content vehicle.

<!-- src: dim03 ^19^ ^20^ ^21^ -->

### 3.2.3 Consoles: Switch-first, Sony with caution, AO never

Console is feasible for a 1–3 person team, but only with a locked SFW build that has already survived Apple and Google review — that survival is the cheapest available stress test of console content compliance. Nintendo is the correct first target: developer registration is free, dev kits cost a few hundred dollars, Lotcheck runs 2–4 weeks plus revisions, and the eShop tolerates more anime fanservice than its reputation suggests (DDLC remains on Switch after Google's removal); the reported ceiling is "no uncensored boobs" — suggestive passes, explicit never.[^13^][^14^] Sony is the trap: since 2017–2018 it has applied unpublished standards beyond the rating boards — Omega Labyrinth Z blocked in the West despite PEGI 18, Senran Kagura's Intimacy Mode cut, heavier PlayStation censorship than Switch in Japan as recently as December 2024 — and Sony PR has stated "guidelines do not exist."[^12^] Budget 6–12 months elapsed for console ports, with failed certification costing 4–8 weeks plus ~15% rework per cycle.[^14^] Above all, AO is commercially fatal — barred by Sony, Nintendo, and Microsoft, refused by most retailers, banned from Twitch — so the adult layer must never approach AO territory on any SKU sharing branding with console builds.[^16^]

<!-- src: dim03 ^12^ ^13^ ^14^ ^16^ -->

## 3.3 Ratings Roadmap

Ratings work is cheap and mostly mechanical — but it contains one permanent decision (never touch AO) and one recurring risk factor (young-looking characters) that must be settled in the art bible, not at submission time.

| Phase | Storefronts | Ratings mechanism | Cost | Key risks & actions |
|---|---|---|---|---|
| **1. PC launch** | Steam, itch.io, GOG | Steam content survey + age gate (no ESRB needed for Steam digital); itch self-tagging; GOG curation[^6^] | $0 (beyond $100 Steam Direct) | Disclose honestly — the survey covers adult content in builds even if inaccessible[^6^]; cap adult cosmetics at "partial nudity/suggestive" (M/PEGI 16–18), not explicit[^18^]; AI disclosure if applicable[^9^] |
| **2. Adult layer (PC only)** | Steam DLC review, DLsite, publisher storefronts | Separate DLC review on Steam; DLsite R-18 category; publisher handles own stores[^4^][^33^] | $0 | Hard ceiling: never AO-equivalent — AO bars console, retail, and Twitch permanently[^16^]; Steam DLC is the only compliant on-platform route post-Sept-2025[^4^] |
| **3. Mobile (6–12 mo post-PC)** | Google Play, App Store | IARC questionnaire → instant free ESRB/PEGI/USK/ClassInd/ACB ratings; Apple's own questionnaire[^6^] | $0 ratings; $25 Google + $99/yr Apple[^21^] | Expect E10+–T / PEGI 7–12 for a genuinely SFW build[^6^]; answer Australia questions conservatively — IARC auto-RCs are stricter than the human Board but appealable (*Silent Hill f*, *Alice: Madness Returns* reversed)[^17^]; keep Apple metadata 4+-safe[^2^]; budget time for anime-art scrutiny[^4^] |
| **4. Console (Switch first)** | eShop, PS Store, Microsoft Store | Free IARC ratings accepted digitally by all three[^15^] | $0 digital; skip physical (ESRB Long Form $3,000 value tier; CERO ¥70k + ¥20k/platform)[^15^] | Submit only a build proven through Apple/Google review; Sony applies unpublished standards — SFW by Sony's de facto line only[^12^]; Australia caps games at R18+; RC is a total sales ban, fines up to AUD 825k[^17^] |

<!-- src: dim03 ^2^ ^4^ ^6^ ^12^ ^15^ ^16^ ^17^ ^18^ ^21^; dim02 ^4^ ^6^ ^9^ ^33^ -->

The economics are the point: a digital-only strategy makes age ratings a zero-cost line item everywhere IARC reaches, while one physical or Japanese multiplatform release would trigger thousands in fees — skip physical entirely. Two durable rules deserve emphasis. First, IARC's automated questionnaire can issue Australian Refused Classification verdicts stricter than the human board's, but documented auto-RCs (*Silent Hill f*, March 2025; *Alice: Madness Returns*) were reversed on appeal — an auto-RC is a delay, not a loss, provided answers were accurate.[^17^] Second, the single largest cross-platform risk factor is young-looking characters in school-coded settings: the Omega Labyrinth Z precedent (PEGI 18, yet banned by the UK VSC and blocked by Sony) turned on characters "of indistinguishable age" in a school environment, and the same logic drives Australian anime RCs, Apple art rejections, and processor review.[^18^] Design rule, locked in Chapter 2's art bible: all characters unambiguously adult in stated age and visual design; no school settings or uniforms on any suggestive cosmetic.

<!-- src: dim03 ^17^ ^18^ -->

## 3.4 The Dual-Build Content Architecture

Every constraint above converges on one engineering requirement that must exist at MVP, not at launch: a content-gated cosmetic layer. Because adult cosmetics can only ever ship as separately reviewed DLC or an off-platform patch, the codebase must maintain clean SFW/NSFW asset separation from day one — retrofitting is far costlier, and a mistake here is precisely the pattern (dormant NSFW assets in a Steam build) that the content survey and post-launch rules now punish.[^6^][^4^] Concretely: a modular cosmetic manifest tagging every cosmetic asset with a content-classification field; physically separated asset directories per classification; feature flags that compile SFW store builds with zero NSFW references; and a per-build content QA pass before every submission — the operational burden even dual-SKU gacha publishers flag as the model's real cost.[^8^]

<!-- src: dim02 ^4^ ^6^; dim03 ^8^ -->

The release flow then follows the architecture:

![Dual-build release flow](images/sec03_dual_build_flow.png)

*Figure: Dual-build release flow — SFW channels vs. adult DLC/patch routes*

<!-- src: dim02 ^20^ ^40^ ^41^ ^42^ ^45^ ^46^; dim09 ^1^ ^16^ ^17^ -->

Two rules govern the adult side of the flow. First, patch-linking is banned on Steam surfaces: Valve has prohibited official discussion or linking of external adult patches on store pages, community hubs, and guides since October 2017, so patch discovery must happen entirely off-Steam — the developer's site, Discord, X/Bluesky, and adult-community channels.[^46^][^47^] Second, payment redundancy is a design principle, not a contingency plan: processor pressure arrives as unannounced ultimatums relayed through intermediaries, as DLsite (Visa/MC suspended since April 2024), itch.io (Stripe), SubscribeStar (March 2026 capitulation), and Kickstarter (May 2026 whiplash — Stripe can freeze approved campaigns mid-funding) all demonstrate.[^39^][^35^][^12^][^23^] Vanilla Stripe prohibits adult content outright and PayPal requires pre-approval with funds freezeable up to 180 days, so direct adult sales must run through high-risk specialists (CCBill, Segpay, Epoch) or — rationally for a 1–3 person team — through storefronts and publishers that absorb processor risk entirely, with platform points or crypto as backup rails.[^40^][^41^][^42^]

<!-- src: dim02 ^35^ ^39^ ^40^ ^41^ ^42^ ^46^ ^47^; dim09 ^12^ ^23^ -->

Platform diversity alone does not equal payment diversity: Steam, itch.io, and DLsite all share the same upstream card-network chokepoint. The resilient configuration is a processor-safe SFW Steam premium engine as the revenue core, adult revenue routed through channels with demonstrated survival under pressure, and community funding treated as bonus rather than rent money. This architecture fixes where each SKU can sell and through which rails — what each channel should charge, the DLC attach-rate targets, and the subscription layer built on top are the revenue-architecture questions taken up in Chapter 4.

<!-- src: dim02 ^35^ ^39^; dim09 ^12^ ^23^ -->

# 4. Monetization, Funding and Marketing

**Bottom line: this project earns money the way Monster Train and Balatro do — a premium $19.99–24.99 Steam game with high-attach cosmetic DLC — and it survives the way Karryn's Prison and the Kagura Games catalog do — with the adult layer contractually and technically severable from the SFW engine.** The median indie game grosses under $5,000 in its first year and the top 10% of releases capture ~90% of indie revenue, so every monetization decision below is subordinate to one discoverability variable: launch wishlists.[^7^] The architecture therefore has three tiers — premium base game (the revenue engine), cosmetic/expansion DLC (the margin multiplier), and subscription/community funding (deprivable bonus income) — sequenced so that no payment-processor shock can kill more than one tier at a time.

<!-- src: dim09 ^7^ -->

## 4.1 Monetization Architecture

### 4.1.1 Primary: premium $15–25 on Steam; Early Access is the real launch

Price the base game at **$19.99–24.99 with a 10–15% launch discount**. The genre anchor is explicit: strategy/roguelike titles hold $14.99–24.99, and Slay the Spire 2 launched into Early Access at $24.99 and sold ~5.3M copies (~$108M) in its first month — ceiling evidence that the $20–25 band is fully accepted for a polished deckbuilder.[^3^][^5^] Pricing below $15 forfeits margin without buying volume: at the observed 0.10–0.15× week-1 wishlist conversion, a game priced over $10 converts at the same rate as a cheap one, so the lower price only shrinks the check.[^25^][^6^]

<!-- src: dim09 ^3^ ^5^ ^25^ ^6^ -->

Treat Early Access launch day as the only launch that matters. Of 2025's EA graduates, only 20% earned more in their 1.0 month than in their EA launch month, and the median 1.0 month delivered just 40% of EA-month revenue — "1.0 will save us" is statistically false.[^31^] Two consequences follow. First, enter EA only when the core loop is polished and the wishlist gate of Section 4.4 is cleared; a weak EA launch cannot be recovered later. Second, budget the full marketing push (creator keys, trailer, press) for EA day one, not for 1.0. Note also that any adult-flagged build is now barred from Steam Early Access entirely, which is one more reason the Steam SKU must be genuinely SFW.[^16^]

<!-- src: dim10 ^31^; dim09 ^16^ -->

### 4.1.2 Secondary: cosmetic and expansion DLC at $3–10, targeting 8–21% attach

Roguelike DLC attach rates run far above Steam's low-single-digit baseline. Monster Train 2's $9.99 "Destiny of the Railforged" DLC sold ~112,000 copies against a 525,000-copy base — a >21% attach, the best of four tracked 2026 roguelike DLCs — with Barony at >19% ($7.99), Ravenswatch at 9% ($7.99), and CloverPit at ~8% ($2.99).[^1^][^2^] Two design rules fall out of the data: (a) **price every DLC at $10 or less** — the top-attach performers all sit at that ceiling — and (b) **never paywall a playable character**: Ravenswatch's Merlin DLC drew divided reviews for exactly that, and a 1–3 person team cannot afford the community trust hit. Ship the first cosmetic DLC 3–6 months post-launch; at 50,000 base owners, a 10–15% attach at $7.99 is $40–60K gross — a second launch's worth of revenue from existing fans.

<!-- src: dim09 ^1^ ^2^ -->

Adult cosmetics follow the same price/attach logic but a different pipe. Since September 2025, Steam prohibits adding NSFW content to an already-reviewed app via updates; new adult content must ship as a separately reviewed DLC or live off-platform.[^16^] Plan A is a reviewed adult cosmetic DLC on Steam at $4.99–9.99. Plan B — the default until Valve's review posture on anime cosmetic DLC is proven — is an external 18+ patch sold via DLsite or a specialist storefront, the model MangaGamer, Denpasoft, and Kagura Games have run since 2017.[^17^] Valve bans advertising or linking such patches on any Steam surface, so patch discovery runs through owned channels (website, Discord, X) only.[^46^] Critically, no adult sale may touch vanilla Stripe or PayPal — both prohibit digital adult content and freeze funds without notice; let a specialist storefront absorb that risk.[^40^]

<!-- src: dim09 ^16^ ^17^; dim02 ^46^ ^40^ -->

### 4.1.3 Tertiary: Patreon/SubscribeStar as deprivable infrastructure, never rent money

A small dev posting regularly can expect **$500–5,000/month** from Patreon or Ko-fi-style subscriptions — meaningful runway extension, not salary.[^15^] The top of the adult-game distribution (DarkCookie's ~33,000 patrons) is a different business entirely and not a plan case.[^14^] Treat every subscription platform as deprivable: SubscribeStar — the main Patreon alternative for adult devs — rewrote its content rules in March 2026 to match processor demands, banning content categories mid-stream; Patreon itself requires ID verification and SFW public pages for 18+ creators.[^12^][^13^] The operational rule: keep all public page content SFW, mirror across Patreon and SubscribeStar, and treat the **email list and Discord as the only portable assets**. Processor risk is systemic and recurring (cross-dimension Insight 5): every adult-adjacent rail shares the same card-network chokepoint, so redundancy means *payment* diversity (Steam rails for SFW, DLsite's points/JCB model or a high-risk processor for adult), not just more storefront logos.

<!-- src: dim09 ^15^ ^14^ ^12^ ^13^; insight 5 -->

![Year-1 gross revenue waterfall — Silver plan case](images/chapter04_revenue_waterfall.png)

*Source: author's revenue scenario model; attach rates and pricing per dim09/dim01 research*

The waterfall above makes the plan case concrete: at the Silver gate (8,000 wishlists, $19.99 base), week-1 conversion at ~12% yields ~960 units, and a 2.5–4× year-1 multiplier produces ~$55K gross from Steam; DLC adds only ~$2.5K at this owner-base scale, Kickstarter ~$20K, and subscriptions ~$8K — roughly **$85K gross year-1**. The shape of the chart is the argument: DLC and subscriptions are rounding errors until the Steam engine is large, which is why Sections 4.3–4.4 gate the launch on wishlists rather than on content completeness. The floor case (5,000 wishlists) lands near $40–50K — survivable for a low-burn team only because the part-time solo / full-time solo / 3-person scenario budgets (Chapter 9, §9.1/§9.3) keep cash burn under $25–40K.

## 4.2 Funding Options

Self-funding is the default and the baseline against which every other option must win on terms. The realistic comparison:

| Funding source | Typical capital | Cost / terms | Processor risk | Adult-compatible? | When to use |
|---|---|---|---|---|---|
| **Self-funding (day job / savings)** | $8–40K cash + opportunity cost | None; full IP and revenue retained | None | Yes | Default; covers Scenario A/B budgets outright |
| **Kickstarter (SFW-only campaign)** | $10–75K (median game campaign ~$20K; deckbuilder comps $12–70K)[^21^][^22^] | ~8–10% platform+processing fees; all-or-nothing | **High** — Stripe can freeze an approved campaign mid-run[^23^] | **No** — zero adult presence on page or rewards | One-shot finishing funds + wishlist amplification event, T-6 to T-3 |
| **Patreon / SubscribeStar subscriptions** | $500–5K/month[^15^] | 7–12% platform fees; ID verification for 18+ | **High** — TOS rewritten under processor pressure (Mar 2026)[^12^] | Yes, paywalled and labeled | Continuous, from first public demo; bonus income only |
| **Mainstream publisher** (Hooded Horse, Paradox Arc, Devolver class) | $100K–$1M+ advance | 20–50% revenue share post-recoup; 42% of deals require full recoup before any split[^45^][^46^] | Low for SFW product | **Effectively no** — adult layer likely disqualifies | Only if <10K wishlists at T-3 and marketing muscle is the binding constraint |
| **Adult-sector publisher** (Kagura Games, Mango Party, Critical Bliss) | Publishing/distribution deal, not cash advance | Publisher share of adult SKU; they absorb processor risk[^19^] | Absorbed by publisher | **Yes — purpose-built** | For the 18+ SKU/patch if self-distribution via DLsite underperforms |

<!-- src: dim09 ^21^ ^22^ ^23^ ^12^ ^15^ ^45^ ^46^ ^19^ -->

### 4.2.1 Reading the table: Kickstarter must be SFW-only; publishers are a fallback, not a plan

**Kickstarter is a marketing event that pays, not a funding strategy.** The video-game category raises only ~$26M/year across ~440–460 successful projects, with a ~35% success rate and a median campaign near $20K; relevant deckbuilder comps span One Step From Eden's $70K down to $12K.[^21^][^22^] Use it for finishing funds ($20–40K goal; the comp range runs $10–75K) timed in the T-6 to T-3 window where it doubles as a wishlist-amplification event. The May 2026 whiplash is the binding constraint: Kickstarter tightened mature-content rules to satisfy Stripe, reverted under outcry nine days later, and warned that **Stripe can still suspend an already-approved campaign mid-funding with funds frozen**.[^23^][^24^] Therefore the campaign page, trailer, and every reward tier must be 100% SFW — no censored previews, no "18+ patch" stretch goals, no adult-artist credits. Anything less converts a finishing-funds tool into a frozen-funds risk.

**Publisher deals trade the game's economics for marketing capability the team lacks.** Standard terms run 20–50% of revenue after recoupment, and 42% of deals pay the developer nothing until the advance fully recoups; red lines are IP assignment, perpetuity grants, cross-collateralization, and vague net-revenue definitions.[^45^][^46^] Pitch currency is wishlists plus demo metrics: with ≥10K wishlists at T-3, negotiate from strength or self-publish; below 5K, publishers either won't engage or will dictate terms. The adult layer structurally excludes Devolver/Playstack-class deals, so contract the SFW game and adult cosmetics as separate products, and route the 18+ SKU to adult-sector publishers (Kagura, Mango Party, Critical Bliss) who already run the censored-Steam + external-patch playbook at scale — Kagura's top title alone is estimated at ~$7.8M net.[^19^][^32^]

<!-- src: dim09 ^21^ ^22^ ^23^ ^24^ ^45^ ^46^ ^19^; dim02 ^32^ -->

## 4.3 Marketing Funnel and Wishlist Economics

### 4.3.1 Wishlist targets and the funnel math behind them

The plan runs on three gates: **5,000 wishlists is the floor** (minimum viable commercial launch), **8,000 is Silver** (a solid indie launch), and **50,000 is Gold** (strong launch; 90K is breakout).[^27^] Conversion at launch is ~11–15% of the wishlist balance in week 1 — ~11 sales per 100 wishlists on 2026 median cohorts, ~15% for games above 25K — with a 10–20× outcome spread between games at equal wishlist counts, which is why demo quality and capsule CTR are managed as inputs, not hopes.[^25^][^26^] The funnel arithmetic: capsule impressions click at 1–5% (below 2% is poor, **≥4% is the threshold most indies miss** — commission professional key art and A/B test in Steamworks), store visits wishlist at 10–20%, so 10K wishlists requires roughly 50–100K store visits — 100K–1M+ social impressions over 6–12 months.[^33^][^34^][^29^]

<!-- src: dim09 ^27^ ^25^ ^26^ ^33^ ^34^ ^29^ -->

Channel priority follows Zukowski's developer-survey ranking: Steam festivals with featuring, then TikTok/Shorts clips, then streamers/YouTubers playing the demo.[^35^] The creator playbook is Balatro's: **mid-sized creators (10K–500K subscribers) drove most of its reach** — mail keys to 30–50 of them with a clear streaming policy and a Discord seed-challenge hook.[^36^] Avoid dev-promo subreddits; their low-intent "supportive" wishlists underconvert and pollute the conversion signal the gates depend on.[^37^] Post where genuine genre players live (r/roguelikes, r/deckbuildergames) and let the anime art travel on X/Bluesky/Pixiv.

<!-- src: dim09 ^35^ ^36^ ^37^ -->

### 4.3.2 Next Fest: an amplifier, not a generator

Steam Next Fest returns scale with the audience already built: February 2026 median gains were ~806 wishlists on self-reported surveys but only ~200 across all 3,500+ demos, and entering below 1,000 wishlists yielded a median of just +322 versus +1,006 for 1K–10K entrants and +5,215 for 10K–100K.[^30^] The strongest controllable lever is timing: **demos live months before the fest earned ~2.5× the median** of demos launched during it.[^31^] The team gets exactly one Next Fest per title, so the entry conditions are non-negotiable: demo live 2–4 months early, ≥1,000 pre-fest wishlists, capsule CTR ≥1.2%, and fest internals of 50–60% visit→demo and 15–20% play→wishlist as the on-the-day dashboard.[^32^] Roguelikes are a strong fest genre (median 800–1,500 wishlists), but the festival multiplies momentum — it does not substitute for it.

<!-- src: dim09 ^30^ ^31^ ^32^ -->

### 4.3.3 Adult-side channels: owned, labeled, and algorithmically suppressed

Adult marketing runs on separate, owned channels — never paid acquisition, since no mainstream ad network accepts adult content.[^42^] On X, labeled NSFW posts are permitted but fully excluded from For You recommendations and ad adjacency, so the working pattern is a SFW main account for the game plus a separate 18+ account for adult cosmetic art, accepting suppression on the latter.[^38^][^39^] Discord permits NSFW only in age-gated channels and bans it from icons, banners, and other non-gatable surfaces — host the SFW community in the main server and quarantine adult discussion in a gated channel or a second server, accepting the added moderation load and loss of partnership eligibility.[^40^][^41^] The doujin circuit (Pixiv, DLsite community, f95zone-type forums) is the highest-intent adult channel for an anime title and costs time, not money. The strategic picture is consistent with Chapter 3: **the SFW Steam game is the discovery engine; the adult layer monetizes an existing fanbase through owned channels** — it can never be the growth plan.

<!-- src: dim09 ^42^ ^38^ ^39^ ^40^ ^41^ -->

## 4.4 12-Month Pre-Launch Timeline with Wishlist Gates

T = EA launch. Gates are binary and quantified; Chapter 9 reuses them as phase exit criteria.

| Window | Actions | Wishlist gate |
|---|---|---|
| **T-12 → T-9** | Steam Coming Soon page live with playable vertical slice; professional capsule art (≥4% CTR target, genre readable at thumbnail)[^33^]; X/Bluesky/Pixiv art posts 3–4×/week; Discord founded (SFW; 18+ channel deferred)[^40^] | **1,000 by T-6** — below this, fix capsule/page before any further spend |
| **T-9 → T-6** | Public demo live (months-before-fest demos earn ~2.5×)[^31^]; devlog clips on TikTok/Shorts; keys to 30–50 mid-size creators (10–500K subs)[^36^]; genuine genre-sub Reddit presence only[^37^] | **3,000–5,000 by T-3 trajectory** |
| **T-6 → T-3** | Steam Next Fest entry with demo already live and ≥1,000 pre-fest wishlists; fest livestream; optional SFW-only Kickstarter as amplification event (§4.2.1)[^30^][^23^] | **5,000 floor after fest** — below 5K, delay launch and re-run demo/creator cycle |
| **T-3 → T-1** | **Go/no-go: launch only at ≥8,000 wishlists** (Silver)[^27^]; press outreach (30+ targets); second creator key wave + VTubers; launch trailer; finalize adult-DLC store plan and processor routing | **8,000 go; 5–8K = hold 1–2 months; <5K = no-go** |
| **Launch week** | 10–15% launch discount; expect 11–15% week-1 conversion (~960–1,200 sales at 8K)[^25^]; drive ≥10 day-1 reviews; ~$8K day-1 revenue targets New & Trending[^35^] | — |
| **T+1 → T+6** | First cosmetic DLC ≤$10 at month 3–6 (attach sweet spot)[^1^]; adult cosmetic DLC via Steam review or DLsite/publisher storefront; Patreon/SubscribeStar upsell to Discord; first 20%+ discount (second wishlist-notification wave)[^48^]; mobile-port decision on 6-month PC data | — |

<!-- src: dim09 ^33^ ^40^ ^31^ ^36^ ^37^ ^30^ ^23^ ^27^ ^25^ ^35^ ^1^ ^48^ -->

The gates encode the median-failure reality directly: below 2,000 wishlists breaking even is very difficult, so the plan never schedules a launch that the funnel has already condemned.[^5^] The 1K gate at T-6 exists because crossing 1,000 pre-fest triples expected Next Fest gains — missing it means the Next Fest slot (one per game, ever) would be wasted, which is the single largest unrecoverable marketing error available to this project.[^30^] The 8K go/no-go at T-3 is deliberately asymmetric: launching at 8K converts to ~$15–22K week-1 gross and a plausible $60–150K year-1 across all tiers, while launching at 3–4K locks in a sub-$10K launch that 1.0 will not rescue (§4.1.1). A miss is not a failure of the plan — it is the plan working: hold the date, re-run the creator and demo cycle, and re-enter the next fest window. The timeline's total marketing cost is deliberately small ($2–5K across capsule art, trailer, and key mailers); the binding resource is the 3–10 hours/week of founder time this funnel consumes for twelve consecutive months.

<!-- src: dim09 ^5^ ^30^ ^25^ -->

# 5. Technology Stack and Game Architecture

The stack decision is settled by evidence rather than preference: **Godot 4.x, GDScript-first, desktop-first export, Unity 6 held as a trigger-gated fallback.** Chapter 4's wishlist gates define what must be built and when; this chapter defines what to build it in. The genre's own lineage makes the call unusually low-risk — the team that invented the modern roguelike deckbuilder evaluated the same constraints, twice reversed course, and shipped the genre's biggest launch on Godot. This chapter specifies the engine, the deckbuilder architecture patterns to implement from day one (including the content-gated cosmetic layer the SFW/adult split demands), the art/animation toolchain, and the cross-platform build sequence, closing with the MCP/agent integration points Chapter 6 builds on.

## 5.1 Engine Decision

### 5.1.1 Recommendation: Godot 4.x, GDScript-first

Every genre-defining deckbuilder shipped on a different stack — Slay the Spire on libGDX, Monster Train and Inkbound on Unity, Balatro on LÖVE/Lua — proving the genre is not engine-bound.[^1^][^3^][^7^] <!-- src: dim04 ^1^ --> <!-- src: dim04 ^3^ --> <!-- src: dim04 ^7^ --> The decisive signal is where that lineage went next: MegaCrit, burned by libGDX's JVM breakage and then Unity's 2023 runtime fee, chose Godot for Slay the Spire 2 and shipped Early Access in March 2026 to ~575k peak concurrent players and 3.3 million first-week copies.[^1^][^2^][^9^][^10^] <!-- src: dim04 ^1^ --> <!-- src: dim04 ^2^ --> <!-- src: dim04 ^9^ --> <!-- src: dim04 ^10^ -->

Godot's momentum corroborates the lineage argument: it passed Unity in GMTK jam usage (47% vs 34% in 2026), roughly doubles its Steam shipments yearly, and went from 2 to 50+ games earning over $1M annually in three years.[^12^][^13^] <!-- src: dim04 ^12^ --> <!-- src: dim04 ^13^ --> Its 2D-first architecture wins on iteration speed (~0.3 s hot reload vs Unity's ~2.5 s), runtime footprint, and mobile binary size.[^14^] <!-- src: dim04 ^14^ --> Mobile — the historical objection — matured in 2025–26: crash rates on shipped titles dropped under 1% after the 4.5.2/4.6 fixes, the Foundation maintains first-party Google Play Billing and StoreKit 2 plugins, and a roguelike deckbuilder (Spin Hero) has already shipped the PC→iOS/Android port.[^25^] <!-- src: dim04 ^25^ --> **GDScript-first** follows directly: C# mobile export remains officially "experimental" and cannot target Web, and deckbuilder logic is not CPU-bound; C# stays available on desktop for ML-adjacent tooling, but no gameplay system should depend on it.[^26^][^27^][^28^] <!-- src: dim04 ^26^ --> <!-- src: dim04 ^27^ --> <!-- src: dim04 ^28^ -->

| Criterion (weight) | Godot 4.x | Unity 6 | Defold | LÖVE/Lua | MonoGame | Unreal | Bevy |
|---|---|---|---|---|---|---|---|
| 2D card-game fit (20%) | **5** — native 2D, Control/UI toolkit suits cards[^11^][^36^] <!-- src: dim04 ^11^ --> <!-- src: dim04 ^36^ --> | 4 — mature but heavier | 4 — excellent 2D perf | 4 — Balatro-proven[^7^] <!-- src: dim04 ^7^ --> | 3 — code-only | 1 — overkill for 2D[^20^] <!-- src: dim04 ^20^ --> | 2 — pre-1.0 |
| Desktop→mobile export (20%) | 4 — premium-ready 2026; C# mobile experimental[^25^][^26^] <!-- src: dim04 ^25^ --> <!-- src: dim04 ^26^ --> | **5** — industry-standard mobile | 4 — tiny builds[^16^] <!-- src: dim04 ^16^ --> | 2 — DIY distribution[^34^] <!-- src: dim04 ^34^ --> | 3 — supported, DIY | 3 | 1 |
| AI-tooling friendliness (15%) | **5** — MCP servers + text scenes + CLI loop[^57^][^59^] <!-- src: dim04 ^57^ --> <!-- src: dim04 ^59^ --> | 4 — best corpus, Unity-MCP 70+ tools[^60^] <!-- src: dim04 ^60^ --> | 2 | 2 | 3 | 4 | 2 |
| Cost & license risk (15%) | **5** — MIT, no fees ever | 3 — free <$200K, then $2,200/seat; trust scar[^65^][^67^][^68^] <!-- src: dim04 ^65^ --> <!-- src: dim04 ^67^ --> <!-- src: dim04 ^68^ --> | **5** — free incl. consoles[^19^] <!-- src: dim04 ^19^ --> | **5** — zlib | **5** — MS-PL | 3 — 5% royalty >$1M[^71^] <!-- src: dim04 ^71^ --> | **5** — MIT |
| Team fit: 1–3 programmers (15%) | **5** — fastest iteration, StS2 proof[^14^] <!-- src: dim04 ^14^ --> | 4 — Asset Store art helps | 3 — Lua-only | 3 — no editor | 2 — all DIY | 1 | 2 |
| Genre precedent & ecosystem (10%) | **5** — StS2, Spin Hero, templates, Mod Loader[^9^][^25^][^43^] <!-- src: dim04 ^9^ --> <!-- src: dim04 ^25^ --> <!-- src: dim04 ^43^ --> | **5** — Monster Train, Inkbound[^3^] <!-- src: dim04 ^3^ --> | 2 | 4 — Balatro | 2 | 1 | 1 |
| Console path (5%) | 3 — W4 Consoles $800–2,000/yr[^72^] <!-- src: dim04 ^72^ --> | **5** — included in Pro | **5** — free w/ approval | 1 | 3 — via porters | **5** | 1 |
| **Weighted total** | **4.70** | 4.20 | 3.55 | 3.15 | 3.05 | 2.35 | 2.10 |

![Engine decision matrix weighted totals](images/roguelike_deckbuilder_plan_sec05_engine_matrix.png)

*Source: weighted scoring of engine criteria per dim04 evidence (weights: 2D fit 20%, mobile export 20%, AI tooling 15%, cost 15%, team fit 15%, genre precedent & ecosystem 10%, console path 5%)*

The matrix's structure matters more than its totals. Godot wins or ties every criterion weighted for *this* project — genre fit, desktop-first export, AI tooling, license risk, team size — and loses only where the weighting says the project shouldn't optimize: console path (5%, deferred to post-launch) and mobile monetization SDK depth, which a premium pay-once title never exercises. Unity's 4.20 is a strong second, not a distant one; its advantages (mobile SDK ecosystem, console inclusion, C# corpus) are real but orthogonal to a desktop-first premium deckbuilder, which is precisely why they belong to the fallback triggers below rather than the primary pick. Defold's economics are excellent but its Lua-only scripting and thin asset ecosystem are a poor fit for a content-heavy deckbuilder built by programmers whose leverage is AI-assisted tooling; LÖVE is Balatro-proven but pushes distribution and editor tooling onto the team; MonoGame, Unreal, and Bevy fail on editor absence, 2D mismatch, and maturity respectively.[^19^][^20^][^34^] <!-- src: dim04 ^19^ --> <!-- src: dim04 ^20^ --> <!-- src: dim04 ^34^ --> One non-obvious row deserves emphasis: AI-tooling friendliness scores Godot *above* Unity despite C#'s larger training corpus, because Godot's fully text-serialized scenes and resources (.tscn/.tres) let an agent do reliable file-level edits and headless CLI test loops without any special bridge — the MCP servers then add live-editor control on top.[^57^][^59^] <!-- src: dim04 ^57^ --> <!-- src: dim04 ^59^ -->

### 5.1.2 Fallback triggers: Unity 6

The fallback is not a hedge; it is a pre-committed switch with named triggers. **Trigger 1 — mobile monetization becomes central.** If the model shifts from premium to ad/IAP/mediation-driven mobile, Godot's SDK gap is disqualifying: GameAnalytics, Amplitude, Adjust, and AppsFlyer ship no Godot bindings, and Unity's monetization tooling remains the industry default.[^15^][^25^] <!-- src: dim04 ^15^ --> <!-- src: dim04 ^25^ --> **Trigger 2 — hiring dominates.** If the team grows past three, the C#/.NET labor market and Unity's deeper MCP tooling (IvanMurzak/Unity-MCP, ~3.9k stars, 70+ tools) outweigh Godot's ergonomics.[^60^] <!-- src: dim04 ^60^ --> **Trigger 3 — console becomes a launch commitment**, since Unity Pro includes console platforms where Godot requires W4 Consoles middleware.[^72^] <!-- src: dim04 ^72^ -->

The fallback carries a priced risk. Unity cancelled the runtime fee in September 2024 and restored per-seat pricing (Personal free under $200K revenue, Pro $2,200/seat/yr), then announced a further 5% Pro/Enterprise increase effective January 12, 2026.[^65^][^67^][^70^] <!-- src: dim04 ^65^ --> <!-- src: dim04 ^67^ --> <!-- src: dim04 ^70^ --> The commitment to let customers stay on their editor version's terms partially mitigates this, but 2023 demonstrated the licensor will attempt retroactive monetization — the exact event that pushed MegaCrit to Godot.[^68^][^69^] <!-- src: dim04 ^68^ --> <!-- src: dim04 ^69^ --> Godot's MIT license eliminates this risk category structurally, not contractually. Discipline on switching: any trigger must fire **before vertical-slice lock**; after that, porting a Resource-based card architecture costs more than any plausible SDK savings, and the correct response to a late-firing trigger is a scoped Unity prototype evaluation, not a rewrite.

## 5.2 Deckbuilder Architecture Patterns

### 5.2.1 Cards-as-Resources, composable effects, seeded RNG, signal-driven battle manager

The canonical deckbuilder architecture is fully documented for Godot and maps onto its type system one-to-one; implement it directly rather than inventing variants.[^36^] <!-- src: dim04 ^36^ --> **Cards are Resources, not scenes.** A `CardData` Resource holds identity (id, cost, type, rarity, upgrade chain) and an array of composable `Effect` Resources (damage, block, draw, apply-status), each parameterized and trigger-tagged; card visuals are separate scenes bound to data at runtime, and `data.duplicate()` on deck insertion guarantees per-instance mutation (upgrades, cost modifiers) never leaks into the shared prototype.[^36^][^37^][^39^] <!-- src: dim04 ^36^ --> <!-- src: dim04 ^37^ --> <!-- src: dim04 ^39^ --> This data/view split is what makes the effect system composable: new cards are authored as data, and new mechanics are new Effect subclasses rather than edits to card logic — which is also the granularity at which an AI coding agent performs best, since each Effect is a small, independently testable unit.

**The battle manager is a signal-driven state machine, not a frame loop.** A single `BattleManager` owns an explicit state enum (PLAYER_TURN, ENEMY_TURN, ANIMATING) gating input during animation resolution; systems communicate via signals rather than direct references, so UI, animation, and game logic stay decoupled.[^36^] <!-- src: dim04 ^36^ --> That decoupling is load-bearing: with no rendering dependency in the battle core, the same logic runs headless as the autoplay simulator powering the ML balance pipeline and bot-driven regression testing — the architecture *is* the mechanism behind this project's differentiating hook.[^I2^] <!-- src: insight I2 --> **Seeded deterministic RNG is a product feature, implemented as one seeded `RandomNumberGenerator` stream per concern** — map generation, shuffle, combat rolls, rewards — so a run is fully reproducible from (seed, version).[^41^] <!-- src: dim04 ^41^ --> At deckbuilder deck sizes (10–40 cards), seeded Fisher–Yates over PCG/xorshift is statistically adequate; the 52-card permutation-space objection (~226 bits) does not apply, but keep streams separated anyway so a change to reward logic never reshuffles combat.[^42^] <!-- src: dim04 ^42^ --> Persist run state (deck, relics, health, map progress) as serialized Resources or JSON.[^36^] <!-- src: dim04 ^36^ --> None of this is built from zero: sundowns/deckbuilder-template provides Godot 4 boilerplate with extensible Card/Deck resource types and a CardDealerSystem on the Mobile renderer; db0's Card Game Framework is the full-featured alternative — fork the template, keep the framework as reference.[^38^][^36^] <!-- src: dim04 ^38^ --> <!-- src: dim04 ^36^ -->

Two project-specific architectural requirements ride on this foundation. First, **the SFW/adult build-variant separation is a day-one architecture decision, not a post-launch retrofit**: a modular cosmetic manifest with clean SFW/NSFW asset separation behind feature flags, such that the adult patch ships as a separately loaded content pack (a DLC PCK) and the SFW mobile SKU falls out as the same codebase with the cosmetic layer gated off.[^I1^] <!-- src: insight I1 --> Second, **everything is plain text**: Godot's .tscn/.tres serialization means card definitions, effect graphs, and UI scenes are diffable, scriptable, and directly editable by LLM agents from the CLI — no MCP bridge required for the file-level loop, which is the property that makes the Chapter 6 workflow cheap.[^59^] <!-- src: dim04 ^59^ -->

### 5.2.2 Modding path: Godot Mod Loader + Steam Workshop

Mod support is a retention multiplier in this genre — Slay the Spire's Workshop ecosystem is a material part of its longevity — and Godot has the most off-the-shelf path of any candidate engine. The Godot Mod Loader (GodotModding org) provides generalized mod loading with direct Steam Workshop and Thunderstore distribution, and is production-proven in Brotato, Dome Keeper, Windowkill, and Luck be a Landlord; a Workshop uploader tool handles the publishing pipeline.[^43^][^44^][^45^] <!-- src: dim04 ^43^ --> <!-- src: dim04 ^44^ --> <!-- src: dim04 ^45^ --> The accepted trade-off is that enabling modding makes decompilation trivial — with Godot it is always possible anyway, so plan for it rather than against it.[^43^] <!-- src: dim04 ^43^ -->

The same mechanism doubles as the adult-content delivery design. Because the cosmetic layer is already a separately loadable content pack (5.2.1), the adult patch can ship through the mod-loading path — an off-platform distributed pack the SFW store builds never reference — mirroring the dual-build pattern Asian adult-leaning titles run today (censored store builds, uncensored PC builds), minus their per-build leakage risk, because our separation is structural rather than curatorial.[^8^] <!-- src: dim03 ^8^ --> Concretely: the Steam build stays strictly SFW, adult cosmetics arrive as a user-installed patch validated by manifest signature, and the mobile/console SKUs compile with the cosmetic flag off and no adult assets in the binary. The distribution constraint becomes an enforced architectural boundary with a single QA surface: verify that no gated asset reaches a store build.

## 5.3 Art/Animation Toolchain

### 5.3.1 Krita primary; Clip Studio later; Aseprite; Spine vs Live2D

**Krita (free, open source) is the primary 2D canvas from day one** — the no-cost entry point with a strong brush engine, official tutorials, and, decisive for this project, an MCP-controllable surface: multiple Krita MCP bridges let an agent read layer trees, paint strokes, and export game-ready PNG/tileset packages while the human watches and can undo, meaning the same agent harness that edits Godot scenes can drive the art tool.[^21^][^3^][^4^] <!-- src: dim07 ^21^ --> <!-- src: dim06 ^3^ --> <!-- src: dim06 ^4^ --> **Clip Studio Paint (PRO $49.99 perpetual) is the upgrade purchase when lineart quality becomes the bottleneck** — it is the de-facto anime/manga industry standard (~55M users) with G-Pen emulation, screentones, and 3D pose models, and frequent 40–60% sales make timing the only real question.[^18^][^19^] <!-- src: dim07 ^18^ --> <!-- src: dim07 ^19^ --> **Aseprite ($19.99–24.99 one-time)** covers any pixel-art elements (VFX frames, icons) at trivial cost.[^49^] <!-- src: dim04 ^49^ -->

For character animation the choice is per-asset-type, and the answer is to **commission rigs rather than self-learn rigging**: **Live2D Cubism** (free tier; Pro indie ~$100/yr under the ¥10M revenue cap) for the breathing/idle "live portrait" character art that anime card battlers standardize on, and **Spine** (Essential $69 / Professional $349 perpetual) for full skeletal battle animations if combat sprites move beyond tweened 2D.[^46^][^47^][^48^] <!-- src: dim04 ^46^ --> <!-- src: dim04 ^47^ --> <!-- src: dim04 ^48^ --> Spine has official Godot runtimes; Live2D's Godot integration is community-maintained, so verify runtime support before committing a rig commission — commissioning to the wrong runtime is the one expensive mistake in this toolchain. DragonBones is the free alternative but its ecosystem momentum has faded; skip it.[^46^][^50^] <!-- src: dim04 ^46^ --> <!-- src: dim04 ^50^ -->

### 5.3.2 Blender NPR if 3D is needed; VRoid as pose reference

The 2D anime look is achievable in-engine: flat-shaded art plus gradient-mapped 2D lighting via Godot's canvas_item shaders (CC0 toon shaders exist as starting points), which a programmer can own outright.[^51^][^52^] <!-- src: dim04 ^51^ --> <!-- src: dim04 ^52^ --> If any 3D enters the pipeline — card-frame renders, promotional shots — **Blender with NPR/cel-shading (inverted-hull outlines, hand-painted shadow textures) is the track where a CS background is a genuine edge**, and it stays optional.[^23^][^24^] <!-- src: dim07 ^23^ --> <!-- src: dim07 ^24^ --> **VRoid Studio (free, commercial use permitted) serves as a pose/angle reference generator** for hand-drawn character work — reference, not output; filtering VRoid screenshots into final art is the skill-bypassing pattern the art plan forbids.[^25^] <!-- src: dim07 ^25^ --> Chapter 7 inherits these toolchain decisions for the learning/hybrid asset strategy.

## 5.4 Cross-Platform Build Strategy

### 5.4.1 Desktop first; gated mobile; console via W4

The sequence is Win/Mac/Linux desktop → iOS/Android → console, with each transition gated on evidence from the previous stage rather than calendar dates. Staggered ports underperform simultaneous launches (11% vs 39% of launch-window engagement captured), so mobile should ship within 6–12 months of PC while marketing momentum persists — the desktop-first plan exists to de-risk content compliance and build the premium brand that premium mobile requires, not to defer mobile indefinitely.[^22^] <!-- src: dim03 ^22^ -->

| Platform | Export path | Compliance/content gates | Cost | Sequencing gate |
|---|---|---|---|---|
| Windows / macOS / Linux | Native Godot export; Steam + itch.io/GOG | Steam content survey; adult build kept in Steam's adult tier or off-platform patch (5.2.2) | $100 Steam Direct | Day one; vertical slice targets desktop only |
| Android | Godot Android export (GDScript — C# export is experimental)[^26^] <!-- src: dim04 ^26^ --> | targetSdk 35 mandatory since Aug 31, 2025; 64-bit native + 16 KB page support; Google Play Billing plugin (Foundation-maintained); **SFW-only SKU** — Play bans sexually suggestive illustrated content outright[^25^][^29^][^30^][^1^] <!-- src: dim04 ^25^ --> <!-- src: dim04 ^29^ --> <!-- src: dim04 ^30^ --> <!-- src: dim03 ^1^ --> | $25 one-time; 15% service fee <$1M/yr[^21^] <!-- src: dim03 ^21^ --> | PC launch traction (≥5K wishlists converted) + touch-UI redesign complete |
| iOS | Godot iOS export via Xcode (macOS or cloud build) | Xcode 26 / iOS 26 SDK builds required since Apr 28, 2026; StoreKit 2 plugin; metadata 4+-safe regardless of rating; expect retroactive anime-art scrutiny[^25^][^2^] <!-- src: dim04 ^25^ --> <!-- src: dim03 ^2^ --> | $99/yr; 15% under Small Business Program[^21^] <!-- src: dim03 ^21^ --> | Same gate as Android; submit with conservative key art |
| Switch / PS5 / Xbox | W4 Consoles middleware (founded by Godot core devs; Switch 2 module added Oct 2025)[^72^][^73^][^74^] <!-- src: dim04 ^72^ --> <!-- src: dim04 ^73^ --> <!-- src: dim04 ^74^ --> | Manufacturer approval; IARC ratings free for digital; cert 2–6 weeks/submission, failed cert = 4–8 week queue reset; **SFW build that already survived Apple/Google review is the cheapest compliance stress test**[^14^] <!-- src: dim03 ^14^ --> | $800/yr one platform, $2,000/yr all three (teams <30, <$300K revenue)[^72^] <!-- src: dim04 ^72^ --> | Post-mobile, Switch first; only after store-review survival |

The engineering work in the mobile transition is not engine porting — it is UX redesign and SDK integration, and card games are not exempt. Balatro's mobile port shipped with bespoke touch interactions (drag-to-buy/sell with haptics) that were later back-ported to PC by a modder; the documented porting failure modes are virtual buttons bolted onto desktop controls, unbudgeted install/patch size, and underestimated SDK/privacy work.[^31^][^33^] <!-- src: dim04 ^31^ --> <!-- src: dim04 ^33^ --> The mitigation is architectural and starts now: build the battle and shop UI on resolution-independent Control layouts with input abstracted behind a controller-agnostic action layer, so the touch redesign is a presentation-layer project, not a gameplay refactor. Godot's billing plugins and sub-1% crash rates mean the store-integration risk is process work, not technology risk.[^25^] <!-- src: dim04 ^25^ --> Console stays optional middleware spend — W4's small-team pricing ($800–2,000/yr) keeps the door open at a cost two orders of magnitude below a porting house ($10k–50k+ per platform), and the SFW-only build that passes Apple review has already cleared the strictest content gate consoles will apply.[^72^][^14^] <!-- src: dim04 ^72^ --> <!-- src: dim03 ^14^ -->

**Chapter 6 handoff.** Godot's all-text scenes, headless CLI, and MCP tooling give an agent both file-level and live-editor control; Chapter 6 specifies the tiered workflow, AGENTS.md discipline, and verification harness that exploit this.[^16^][^28^][^59^][^19^][^21^] <!-- src: dim05 ^16^ --> <!-- src: dim05 ^28^ --> <!-- src: dim04 ^59^ --> <!-- src: dim05 ^19^ --> <!-- src: dim05 ^21^ -->

# 6. AI-Augmented Development Workflow

Chapter 5 settled *what* gets built and in which engine; this chapter settles *how much of it the AI writes*. The answer is a spectrum, not a binary: the same engineer will use a browser chat for an architecture question, a CLI agent for boilerplate, a spec-driven loop for pre-designed systems, and full feature generation — under mandatory review — for well-instrumented features. That four-tier model is not a convenience ranking; it is a risk-allocation scheme derived from a contested but convergent evidence base. The operating posture this chapter recommends is **aggressive but gated**: tier C (agent implements human-designed architecture against human-written tests) as the default working mode, with every tier wrapped in mechanical verification. The genre helps. A roguelike deckbuilder's core — card effects, combat math, relic interactions, seeded run generation — is deterministic, pure logic, which benchmarks identify as the exact task class where coding agents perform best.

## 6.1 The Evidence on AI Coding Productivity

### 6.1.1 An honest picture: the studies conflict because the contexts differ

The productivity literature does not support a single number, and any plan that quotes one is cherry-picking. The strongest skeptical result is METR's 2025 randomized controlled trial: 16 experienced open-source developers, working on mature repositories they had maintained for years, were **19% slower** with early-2025 AI tools — while believing, both before and after, that the tools had made them roughly 20% faster.[^1^] <!-- src: dim05 ^1^ --> The slowdown traced largely to review and integration overhead on generated output. The vendor-side literature shows the opposite sign on different tasks: GitHub's controlled study reported 55–56% faster completion, McKinsey's laboratory experiment up to 2×, and Google's enterprise RCT a 21% speedup — while Google's own DORA report associated higher AI adoption with a 7.2% *decrease* in delivery stability.[^3^] <!-- src: dim05 ^3^ --> METR's 2026 follow-up complicates the skeptical result without overturning it: with newer tools, returning developers showed an estimated 18% speedup, but 30–50% of participants refused to complete tasks without AI, so selection effects make the effect size unmeasurable.[^2^] <!-- src: dim05 ^2^ --> The reconciliation — stated bluntly by one practitioner survey — is that "the delta is the structure of the inputs and the seniority of the human reviewing the diff": greenfield, well-specified tasks with senior review land near the vendor numbers; sprawling, familiar codebases land near METR's.[^4^] <!-- src: dim05 ^4^ --> <!-- src: cross_verification conflict 1 -->

![Measured productivity effects of AI coding tools across studies](images/roguelike_deckbuilder_plan_sec06_productivity.png)

The durable findings beneath the conflicting point estimates are three. First, perceived speedup systematically exceeds measured speedup — the METR perception–reality inversion (+20% felt, −19% actual) is the single most important number in this literature for planning purposes, because it means self-assessment cannot be trusted and cycle time must be measured.[^1^] <!-- src: dim05 ^1^ --> Second, verification is the bottleneck everywhere: Sonar's 2026 survey (1,100+ developers) found 96% do not fully trust AI-generated code, teams spend ~24% of the work week checking it, and 38% find reviewing AI code harder than reviewing a colleague's.[^11^] <!-- src: dim05 ^11^ --> Third — and decisive for genre selection — game-specific benchmarks stratify sharply by task type. GameDevBench (333 real Godot 4 tasks, ICML 2026) finds the best agent solves only ~47% of tasks unaided and ~70% at the October 2026 frontier, but gameplay-logic tasks succeed at ~51% against ~32–33% for 2D graphics/UI; giving the agent screenshots and gameplay video adds ~11 points.[^19^] <!-- src: dim05 ^19^ --> End-to-end whole-game generation tops out at ~41% on GameCraft-Bench — the agent cannot replace the designer or architect.[^20^] <!-- src: dim05 ^20^ -->

| Study (year) | Design | Finding | Load-bearing caveat |
|---|---|---|---|
| METR RCT (2025)[^1^] <!-- src: dim05 ^1^ --> | 16 experienced OSS devs, 246 real tasks, random assignment | **−19%** completion time; devs believed +20% | Early-2025 tools; mature, AI-unfamiliar codebases — not greenfield |
| METR follow-up (2026)[^2^] <!-- src: dim05 ^2^ --> | 57 devs, 800+ tasks, newer tools | +18% returning / +4% new devs | Selection effects (devs refuse no-AI tasks) make sizing unreliable |
| GitHub / Peng et al. (2023)[^3^] <!-- src: dim05 ^3^ --> | Controlled vendor study | **+55–56%** on a scoped greenfield task | Narrow, well-specified task; vendor-run |
| McKinsey lab (2023)[^3^] <!-- src: dim05 ^3^ --> | Laboratory experiment | Up to **2×** on some tasks | Lab conditions; documentation/boilerplate-heavy tasks |
| Google RCT / Paradkar et al. (2024)[^3^] <!-- src: dim05 ^3^ --> | Enterprise RCT | **+21%** speedup | Enterprise codebase context; DORA pairs it with −7.2% delivery stability |
| GameDevBench (2026)[^19^] <!-- src: dim05 ^19^ --> | 333 real Godot 4 tasks, deterministic verification | ~51% gameplay logic vs ~32–33% graphics/UI; **+11 pts** with visual feedback | Agent capability ceiling, not human+agent throughput |
| GameCraft-Bench (2026)[^20^] <!-- src: dim05 ^20^ --> | End-to-end playable-game generation | Best agent ~41% | Confirms one-shot full-game generation is unsolved |

The ledger's pattern is more informative than any row. Every large positive number comes from tasks that are greenfield, narrowly specified, or both; the sole large negative number comes from the opposite setting. A solo developer building a new game from an empty repository occupies the favorable end of that spectrum — the workload resembles Peng's greenfield task far more than METR's million-line mature repos. But the deckbuilder enjoys a second, rarer advantage: GameDevBench's task stratification maps almost perfectly onto the game's architecture, because card-effect resolution, combat state machines, and seeded map generation are exactly the "gameplay logic" tier where agents score ~1.6× better than on visual work. The correct inference is not "AI will double development speed" but "the logic core is the best-case genre for agent assistance, while shaders, animation polish, and UI layout are where agents fail most and need visual feedback loops." The plan therefore pairs every agent-facing task with a deterministic target — tests, headless runs, screenshot diffs — because that instrumentation is what converts benchmark capability into actual throughput.[^19^][^28^] <!-- src: dim05 ^19^ --> <!-- src: dim05 ^28^ -->

### 6.1.2 Risk ledger: what the evidence says goes wrong

Four risks are documented well enough to price into the workflow. **Consolidation debt** is the largest long-term exposure: GitClear's analysis of 211 million changed lines found copy-pasted code rising from 8.3% to 12.3% of changes (2020→2024) while refactored code collapsed from 24.1% to 9.5%, with code clones growing roughly fourfold — the failure mode is behavioral (generation is free, so teams paste more and consolidate less), which means discipline, not tool choice, is the countermeasure.[^29^] <!-- src: dim05 ^29^ --> **Defect density**: CodeRabbit's review of 470 open-source PRs found AI-generated code carries 1.7× more issues than human code (logic errors 1.75×, security findings 1.57×), correlational but convergent with Veracode's finding that ~44% of AI generation tasks introduce a risky vulnerability.[^12^][^10^] <!-- src: dim05 ^12^ --> <!-- src: dim05 ^10^ --> **Legal exposure** is low but unresolved: Doe v. GitHub, argued at the Ninth Circuit in February 2026, will determine whether DMCA §1202(b) requires identical copies, and compliance audits now scan AI output at snippet level for license conflicts.[^30^] <!-- src: dim05 ^30^ --> **Skill atrophy** is real but asymmetric: Anthropic's 2026 RCT found AI-assisted developers scored 17% lower on comprehension tests, and an MIT EEG study on cognitive offloading documents the mechanism; for a senior engineer the risk is not failing to learn but losing fluency in one's own codebase — 61.3% of developers cite "wanting to fully understand their own code" as a reason they distrust AI answers.[^33^][^5^] <!-- src: dim05 ^33^ --> <!-- src: dim05 ^5^ --> <!-- src: insight ^4^ -->

The mitigation pattern is uniform across all four: write the core architecture (card-effect DSL, combat state machine, run generator) personally, read every diff, keep commit-per-AI-change provenance, and schedule consolidation passes — none of these are optional process garnish, they are the priced cost of the speed gains in §6.1.1. Stack Overflow's 2025 survey frames the adoption reality: 84% of developers use or plan to use AI tools, but only 2.6% of experienced developers highly trust the output, and 45% say debugging AI-generated code takes longer than writing it themselves.[^5^] <!-- src: dim05 ^5^ --> Skepticism at that magnitude, concentrated in exactly the demographic this project's developer belongs to, is a signal to build verification into the pipeline rather than a reason to abstain.

## 6.2 The Four-Tier Augmentation Model

The spectrum below mirrors how senior developers actually use LLMs in 2026, formalized into a tier structure with explicit entry criteria and guardrails. The design rule is **match tier to task verifiability, not task size**: a tier is justified only when a mechanical oracle exists (tests, linters, headless runs, screenshot diffs) at a proportionate strength, because the §6.1 evidence shows review overhead is what converts felt speedup into real slowdown.[^1^][^19^] <!-- src: dim05 ^1^ --> <!-- src: dim05 ^19^ -->

### 6.2.1 Tier definitions, tools, and guardrails

| Tier | Tool | Use case | Guardrails |
|---|---|---|---|
| **A — Browser Q&A** (no repo access) | Claude / ChatGPT web chat | Architecture tradeoffs, card-pool balancing math, RNG design, engine-version gotchas, rubber-ducking design ideas | Zero repo access = zero review burden and zero IP contamination; still verify every Godot 3-vs-4 syntax claim before applying an answer[^21^][^22^] <!-- src: dim05 ^21^ --> <!-- src: dim05 ^22^ --> |
| **B — CLI boilerplate** | Aider (free, BYOK) or Claude Code | Card/relic data schemas, enum/event definitions, save-system serialization, GUT test scaffolding, localization tables | Git-native: every edit is a commit, review = `git diff`, revert = `git revert`; `gdlint` + `godot --headless --check-only` run in the loop[^9^][^21^][^28^] <!-- src: dim05 ^9^ --> <!-- src: dim05 ^21^ --> <!-- src: dim05 ^28^ --> |
| **C — Spec-driven implementation of pre-designed architecture (DEFAULT MODE)** | Claude Code + `AGENTS.md`/`CLAUDE.md` pinning Godot 4.x, GDScript-only | Card-effect DSL interpreter, combat state machine, seeded run generator, deck/reward systems — anything with a human-written spec and tests | Human writes spec.md (behavior, edge cases, interfaces) → agent writes failing tests → human commits tests → agent implements without modifying tests; independent subagent checks for test overfitting; review every diff line-by-line[^23^][^25^][^24^] <!-- src: dim05 ^23^ --> <!-- src: dim05 ^25^ --> <!-- src: dim05 ^24^ --> |
| **D — Full feature generation with mandatory human edit pass** | Claude Code + godot-mcp + screenshot-diff harness | Vertical-slice features behind an approval gate, e.g. a new battle screen iterated against screenshot comparisons | Ask → present options → human decides → draft → approve protocol; checkpoint before every agent run; kill bad trajectories early rather than salvaging them; never for whole-game generation (~41% ceiling), art direction, or balance tuning[^26^][^20^][^23^] <!-- src: dim05 ^26^ --> <!-- src: dim05 ^20^ --> <!-- src: dim05 ^23^ --> |

Tier C is designated the default for three convergent reasons. First, it is where the evidence places the senior-engineer advantage: the reconciliation of the productivity literature is that structured inputs plus senior review produce compounding velocity, while loose tickets produce rework at machine speed — spec-driven development is precisely "structured inputs" operationalized, with explicit control points where the human rejects or refines before code multiplies.[^4^][^25^] <!-- src: dim05 ^4^ --> <!-- src: dim05 ^25^ --> Second, it preserves the skill-atrophy countermeasure by construction: the human remains the author of the architecture, the card-effect DSL, and the run generator, so fluency in the codebase's load-bearing parts never transfers to the agent.[^33^] <!-- src: dim05 ^33^ --> Third, it aligns with what the benchmarks reward — agents succeed where a deterministic target exists, and the spec-plus-tests protocol manufactures that target for every task.[^19^][^23^] <!-- src: dim05 ^19^ --> <!-- src: dim05 ^23^ --> Anthropic's own published workflow (tests committed before implementation, agent forbidden to modify them, screenshot iteration for UI, frequent checkpoints with willingness to restart) is the reference implementation, and the existence of cloneable Godot-oriented agent scaffolds with the same approval protocol built in confirms this is a solved pattern, not an experimental one.[^23^][^26^] <!-- src: dim05 ^23^ --> <!-- src: dim05 ^26^ -->

Two operational rules complete the model. **Demotion rule:** measure cycle time (task start → merged, tested code) per task class monthly; if a task class does not beat hand-writing after a fair trial, demote it one tier — this is the direct counter to the METR perception trap.[^1^][^2^] <!-- src: dim05 ^1^ --> <!-- src: dim05 ^2^ --> **Tier D entry gate:** a feature enters tier D only after its screenshot-diff harness and headless test command exist; the documented on-genre precedent — a card-game UI built entirely through Claude Code with the editor opened once, iterating against a custom screenshot-comparison runner — demonstrates the ceiling of this tier, and its transferable element is the verification loop, not the agent.[^21^][^19^] <!-- src: dim05 ^21^ --> <!-- src: dim05 ^19^ -->

## 6.3 Agentic Toolchain Integration

### 6.3.1 MCP servers: one agent harness spanning engine and tools

The Model Context Protocol layer is what turns a coding agent from a text generator into a closed-loop developer. Godot ships no official AI integration, but the third-party ecosystem is dense: Coding-Solo/godot-mcp (MIT, 5.7k stars) launches the editor, runs the project, and captures debug output, while hi-godot/godot-ai exposes 46 tools and 120+ operations for Godot 4.7+; the best bridges let the agent read the scene tree, read editor errors with file and line, run the game, inject input, and screenshot the viewport — the visual feedback worth ~11 points of task success.[^16^][^19^] <!-- src: dim05 ^16^ --> <!-- src: dim05 ^19^ --> Two documented caveats must be configured around: some bridges write to disk in ways Godot's undo cannot reach (use the bridge's own undo tool), and only one editor instance can be bridged at a time.[^16^] <!-- src: dim05 ^16^ --> The same protocol covers the adjacent toolchain if it is ever needed: Unity's MCP ecosystem is the most mature (IvanMurzak/Unity-MCP offers a full develop-and-test loop inside the compiled game, and Unity shipped an official MCP server in May 2026 at $10/mo), which keeps the Chapter 5 fallback trigger exercisable without retooling the agent harness.[^14^][^15^] <!-- src: dim05 ^14^ --> <!-- src: dim05 ^15^ --> Blender MCP is real two-way control but prototyping-grade — weak at organic modeling, clean topology, and complex node graphs — and its documented guardrails generalize to all engine MCPs: sandbox file first, disable destructive tools, checkpoint before multi-step operations.[^17^][^18^] <!-- src: dim05 ^17^ --> <!-- src: dim05 ^18^ -->

Context engineering is the second half of integration, and it is where GDScript's known weakness is neutralized. Models mix Godot 3 and Godot 4 syntax (`KinematicBody2D`, `yield`) because of training-data composition; the fix is mechanical: pin the engine version in `AGENTS.md` ("Godot 4.x, GDScript only, no Godot 3 APIs"), declare the exact test and lint commands, and put `godot --headless --check-only --script <file>.gd` in the agent's loop.[^21^] <!-- src: dim05 ^21^ --> The context files themselves follow the convergent best practice: under 200 lines, scoped per directory, structured as Overview / Commands / Conventions / Boundaries / Ask-first / Never, with an explicit architecture map (autoloads, event bus, card DSL location) — and never as the only enforcement, because hooks, permissions, CI gates, and deny lists are what actually constrain the agent.[^24^] <!-- src: dim05 ^24^ --> Permission posture follows the standard deny/ask/allow split: allow routine test/lint/build commands, ask-first for git push and destructive operations, deny access to secrets, and treat the project-scoped `.mcp.json` as code that travels with the repo and deserves review.[^34^] <!-- src: dim05 ^34^ -->

### 6.3.2 Verification layer and the concrete tool stack

The verification layer is non-negotiable infrastructure, budgeted before any agent subscription. A deckbuilder is unusually testable — card effects, damage math, relic interactions, and seeded run generation are pure logic — so GUT (Godot Unit Test) covers the core deterministically, gdtoolkit (`gdlint`/`gdformat`) enforces style, `godot --headless` runs the suite in CI, and property-based tests assert run-generator invariants (seed determinism, map reachability, no soft-locks).[^28^][^25^] <!-- src: dim05 ^28^ --> <!-- src: dim05 ^25^ --> On top of that sit three standing disciplines: **every diff is human-reviewed** at the same standard as a junior hire's PR (the CodeRabbit 1.7× defect rate is the price of skipping this); **scheduled weekly consolidation passes** counter the GitClear copy-paste drift, with the agent itself doing duplication detection under review; and **monthly cycle-time measurement** enforces the demotion rule of §6.2.[^12^][^29^][^11^] <!-- src: dim05 ^12^ --> <!-- src: dim05 ^29^ --> <!-- src: dim05 ^11^ --> Export-to-device testing starts early because editor behavior can differ from exported builds.[^28^] <!-- src: dim05 ^28^ -->

| Component | Tool | Monthly cost (Oct 2026 snapshot) |
|---|---|---|
| Primary agent (tiers B–D) | Claude Code — Pro $20; Max 5× ~$100 when daily-driving | $20–100[^8^] <!-- src: dim05 ^8^ --> |
| Alternative/co-pilot agent | Codex CLI (ChatGPT Plus; Terminal-Bench leader at 89.5%) | $20[^6^] <!-- src: dim05 ^6^ --> |
| Editor bridge | Coding-Solo/godot-mcp or hi-godot/godot-ai (both MIT) | $0[^16^] <!-- src: dim05 ^16^ --> |
| Boilerplate channel | Aider (open source, BYO API key, commit-per-edit) | $0 + API usage[^9^] <!-- src: dim05 ^9^ --> |
| In-editor autocomplete | Community Copilot plugin for Godot's script editor | $0–10[^16^] <!-- src: dim05 ^16^ --> |
| Verification stack | GUT + gdtoolkit + headless CI + screenshot-diff harness (self-hosted) | $0[^28^] <!-- src: dim05 ^28^ --> |
| **Total** | | **$20–100/mo typical; ~$130 ceiling** |

The stack's economics deserve one paragraph because pricing in this category has been volatile through 2026 and every figure above is a dated snapshot to re-verify before subscribing.[^7^] <!-- src: dim05 ^7^ --> For a solo developer coding daily, a flat subscription beats per-token API metering — the guidance is Pro at $20 for light use, Max at ~$100 for steady daily agent work, and pay-as-you-go API only for bursty rhythms.[^8^] <!-- src: dim05 ^8^ --> Claude Code is the primary pick on capability grounds: top-tier on both Terminal-Bench (89.1%) and GameDevBench (67.3%), with the strongest instruction-following record for spec-driven work; Codex CLI is a legitimate co-leader (89.5% Terminal-Bench, ~70% GameDevBench on the October leaderboard) and the rational choice if the developer already pays for ChatGPT Plus.[^6^][^19^] <!-- src: dim05 ^6^ --> <!-- src: dim05 ^19^ --> Everything else in the stack is free and open source, which is deliberate: the spend concentrates on model quality, where the evidence shows returns, while the verification layer — the part that determines whether the speed is real — costs nothing but discipline. The honest ROI framing includes the ~24%-of-week verification tax from §6.1: the stack pays for itself only if measured cycle time, not felt speed, improves.[^11^][^1^] <!-- src: dim05 ^11^ --> <!-- src: dim05 ^1^ -->

## 6.4 Compliance

### 6.4.1 Steam disclosure and authorship evidence

The compliance surface for this workflow is narrow and mostly favorable. Valve's January 2026 AI disclosure rules explicitly exempt development-efficiency tools: AI coding assistants used on the game's GDScript require **no disclosure**; disclosure attaches only to AI-generated content players consume — shipped art, text, audio, marketing assets, or live runtime generation (which additionally requires documented guardrails).[^32^] <!-- src: dim05 ^32^ --> For this project the flashpoint is therefore Chapter 7's art pipeline, not this chapter's code pipeline, and disclosure of player-facing AI-assisted art is both the conservative legal reading and mainstream practice — roughly one in three new releases disclosed AI use by mid-2026.[^32^] <!-- src: dim05 ^32^ --> <!-- src: dim06 ^37^ -->

Copyright strategy reinforces a habit this workflow already imposes. The settled position — USCO's January 2025 guidance, with the human-authorship requirement confirmed when the Supreme Court denied certiorari in Thaler v. Perlmutter in March 2026 — is that purely AI-generated output is uncopyrightable, prompts alone do not confer authorship, and human selection, arrangement, and modification are what create protectable contribution.[^31^] <!-- src: dim05 ^31^ --> <!-- src: dim06 ^43^ --> <!-- src: dim06 ^44^ --> Git history with commit-per-AI-change is therefore not merely a review mechanism; it is the human-authorship evidence trail, documenting which parts of the codebase carry protectable human contribution.[^31^] <!-- src: dim05 ^31^ --> Two hygiene rules cover the residual IP risk: enable public-code-match blocking where the tool offers it, and never paste GPL/AGPL code into prompts, pending the Doe v. GitHub resolution of snippet-level liability.[^30^] <!-- src: dim05 ^30^ -->

The harness discipline defined here — one agent client, MCP bridges into the tools, checkpoint-before-agent-runs, provenance retained by construction — does not stop at the engine. Chapter 7 extends the identical architecture to art production, where Krita MCP servers expose the canvas as an agent-controllable surface and ComfyUI MCP servers let the same harness parametrize and execute diffusion workflows; the investment compounds because the protocol, the permissions model, and the provenance habits are already built.[^3^][^11^] <!-- src: dim06 ^3^ --> <!-- src: dim06 ^11^ --> <!-- src: insight ^4^ -->

# 7. Art Production: Learning Path and AI-Augmented Pipeline

Chapter 6 introduced a four-tier model of AI involvement in code — from Q&A and explanation through CLI boilerplate generation (Aider/Claude Code), spec-driven implementation of pre-designed systems, and full feature generation under mandatory human review. This chapter maps the same tiering onto art, with one asymmetry that drives every decision below: code is a means to an end here, but drawing is also an end in itself. The one-shot prompt-to-image "slot machine" approach is rejected on three independent grounds — pedagogical, legal, and commercial. What emerges instead is a single pipeline in which the workflow that maximizes skill acquisition is *the same workflow* that maximizes copyright protection and community trust. That triple convergence is why this is the report's longest chapter.

## 7.1 The Learning Investment

### 7.1.1 Realistic curve: weeks to placeholders, 700–800 hours to competence

The honest answer to "how long until I can draw the game's art?" is two timelines stacked together. Game-usable *placeholder* art arrives in weeks: the programmer-art learning path — designed for engineers making indie games — produces shippable placeholder assets at 15–30 minutes of daily practice within 1–4 weeks per stage, and most indie developers never need its advanced stages.[^31^] <!-- src: dim07 ^31^ --> Slay the Spire shipped into Early Access with deliberately rough card art, and its 2026 sequel launched with "did my homework on the bus" placeholder doodles the community embraced as an anti-AI-placeholder statement; readability and consistency, not rendering polish, are what card art needs early.[^49^] <!-- src: dim07 ^49^ -->

Competent anime *illustration* is the longer arc: **~700–800 cumulative hours of deliberate practice, reached in 12–24 months at roughly one hour per day**. This triangulates from a documented self-taught learner who went from complete beginner to competent in one year at ~3 h/day (~1,000 hours), implying 2.5–3 years at a sustainable 1 h/day pace — with the anime style layer arriving well before full polish.[^32^] <!-- src: dim07 ^32^ --> Drawabox, the standard zero-to-fundamentals curriculum, reports completion times from five months to two years.[^1^] <!-- src: dim07 ^1^ --> Inter-learner variance is enormous (chess masters range from 728 to 16,120 hours), so treat these as planning midpoints, not promises.[^17^] <!-- src: dim07 ^17^ --> The encouraging counterweight is the steep front of the curve: the first ~20 hours of focused practice produce dramatic visible gains — worth pre-committing to before judging aptitude, since weeks 2–6 are the classic quitting window.[^16^] <!-- src: dim07 ^16^ -->

Per-piece time feeds production planning: practitioner logs put a developing artist at 2–3 hours for a face, 7–9 hours for a detailed single character, 12–14 for a full body.[^14^] <!-- src: dim07 ^14^ --> Expect ~7–12 hours per finished card illustration by Phase 3 (measure real velocity there), tightening to ~5–8 hours per card at ~700 cumulative hours — the input to the learn-vs-outsource math in §7.2.

![Cumulative learning-hours roadmap against competence thresholds](images/ch7_learning_hours_roadmap.png)

*Source: author's synthesis of learning-curve evidence (dim07 ^31^ ^32^ ^1^)*

### 7.1.2 Curriculum: fundamentals first, anime layer second, one canvas

The recommended sequence is deliberately unoriginal — it is the path the practitioner community has converged on for adults starting from zero. **Stage one is Drawabox** (free; pay only for official critiques): mark-making, ellipses, boxes, and perspective construction at ~1 h/day, with homework critique from its large Discord.[^1^][^2^] <!-- src: dim07 ^1^ --> <!-- src: dim07 ^2^ --> **Stage two is figure work**: Drawabox through lesson 5, then gesture/figure construction, then Proko's Figure Drawing Fundamentals (~$109) and Anatomy — expect three-plus months on gesture and mannequinization before it clicks, which is normal.[^5^][^6^][^7^] <!-- src: dim07 ^5^ --> <!-- src: dim07 ^6^ --> <!-- src: dim07 ^7^ --> **Stage three is the anime layer** applied *on top of* fundamentals: Anime Art Academy (~$67/month) pairs English lectures with red-line corrections from Japanese professional illustrators — the highest-leverage paid spend in the curriculum for a 3–6 month window — while Udemy's Anime Academy (60+ hours, often discounted to $15–25) is the budget alternative.[^10^][^12^][^13^] <!-- src: dim07 ^10^ --> <!-- src: dim07 ^12^ --> <!-- src: dim07 ^13^ --> Vendor testimonials claiming zero-to-confident in three months are best-case, selection-biased outcomes.[^12^] <!-- src: dim07 ^12^ -->

Tooling stays minimal to avoid tutorial hell. **Krita is the primary canvas from day one** — free, open-source, with official inking/flat-coloring tutorials, and named by Ctrl+Paint (a free Khan-Academy-style video curriculum) as an equivalent alternative to Photoshop.[^21^][^8^][^9^] <!-- src: dim07 ^21^ --> <!-- src: dim07 ^8^ --> <!-- src: dim07 ^9^ --> **Clip Studio Paint enters around Phase 3** (~$50 perpetual on sale) when manga-grade G-Pen line work, screentones, and 3D pose models justify it.[^18^][^20^] <!-- src: dim07 ^18^ --> <!-- src: dim07 ^20^ --> VRoid Studio (free, commercial use permitted) serves from Phase 2 as a pose/angle *reference* generator — legitimate and skill-preserving, unlike filtering its output into final art.[^25^] <!-- src: dim07 ^25^ --> Blender NPR (cel shading, inverted-hull outlines, hand-painted shadow textures — the documented Genshin-style recipe) is an optional Phase 4 specialization where a programmer's node-graph fluency is a genuine edge.[^23^][^24^] <!-- src: dim07 ^23^ --> <!-- src: dim07 ^24^ --> Marc Brunet's ART School (~90 hours of video; expect 3–5× that in practice hours) is the recommended color/light and character-design supplement.[^4^] <!-- src: dim07 ^4^ -->

### 7.1.3 Learning science for analytical adults

The adult autodidact's advantage is metacognition, and the learning-science literature converts directly into operating rules. **Deliberate practice** (Ericsson) — one isolated sub-skill per session, full concentration, immediate feedback, difficulty at the edge of ability, in 60–90 minute blocks — is the validated framework; its absence produces "one year of experience repeated ten times."[^27^] <!-- src: dim07 ^27^ --> **Spacing and interleaving**: a 254-study meta-analysis confirms distributed beats massed practice, so perspective, gesture, anatomy, and value drills should rotate on an expanding schedule (1d/7d/16d/35d-style) rather than being binged — a rotation planner, not flashcards.[^29^][^30^] <!-- src: dim07 ^29^ --> <!-- src: dim07 ^30^ --> Programmers benefit specifically from instrumentation: a practice log (hours, sub-skill, self-score) turns an intangible skill into a dashboard, and posting work publicly every week is both feedback channel and pre-commitment device against the weeks 2–6 frustration barrier.[^27^][^16^] <!-- src: dim07 ^27^ --> <!-- src: dim07 ^16^ --> The programmer-art community's central warning applies verbatim: the most common failure is jumping straight to "real art" — the same mistake as learning to code by starting with a AAA engine.[^31^] <!-- src: dim07 ^31^ -->

The consolidated roadmap (at ~1 h/day; doubling pace compresses to ~12–14 months): **Phase 0** (weeks 1–2, ~10 h) — Krita setup, pen tablet, Ctrl+Paint basics, a baseline drawing filed away for month-6 comparison, community joins, practice log. **Phase 1** (months 1–4, ~120 h) — Drawabox lessons 0–2 plus the 250-box challenge under the 50% rule (half the time drawing for fun), daily 15-minute gesture warm-ups; *milestone: card frames, icons, and placeholder art for a 30-card prototype self-drawn*. **Phase 2** (months 5–8, ~120 h) — Drawabox 3–5, Proko figure fundamentals, first anime-construction study, spaced rotation begins; *milestone: 5–8 hero/enemy sketches, first OC posted for critique*. **Phase 3** (months 9–14, ~180 h) — Proko Anatomy plus Anime Art Academy's correction tier, CSP adoption, color & light study, one public art challenge; *milestone: final-quality art for a 10-card vertical slice plus 2 portraits — the velocity-measuring gate*. **Phase 4** (months 15–24, ~300 h) — specialization in 2D illustration polish or the Blender NPR track; *milestone: full demo art pass of 30–50 cards, 3–5 key characters, 2–3 backgrounds*. Cumulative: ~730 hours, landing inside the competence band in the chart above.

## 7.2 Learn-vs-Outsource Economics

The financial benchmark is stark: fully outsourcing an anime deckbuilder's art — ~100 unique card illustrations, ~10 portraits, backgrounds, UI — runs roughly **$6,000–$25,000** at market rates, and studio-tier outsourcing pushes higher.[^45^][^46^][^47^][^51^] <!-- src: dim07 ^45^ --> <!-- src: dim07 ^46^ --> <!-- src: dim07 ^47^ --> <!-- src: dim10 ^51^ --> But the correct frame is not "learn *or* buy"; it is a per-asset-type allocation where each row optimizes a different variable — learning value, marketing ROI, or calendar risk.

| Asset type | Quantity | Outsource cost (market) | Self-production cost | Recommended owner |
|---|---|---|---|---|
| Placeholder / prototype card art | 30–50 | n/a (not worth buying) | Weeks 2–8 of practice; minutes-to-hours each | **Self** — it *is* the homework |
| Final card illustrations | ~100 | $25–60 simple; $60–150 stylized; $80–250 rendered (custom quotes $50–300/card)[^43^][^44^] | ~5–8 h/card at ~700 h skill; 500–800 h total | **Self**, upgraded in passes |
| UI kit, card frames, icons | 1 kit | $500–1,500 | Phase 1–2 skill; 40–80 h | **Self** — consistency-critical, repetition is training |
| Key characters | 2–5 | $100–500+/character commission; $250–2,500 studio tier[^43^][^51^] | 12–20 h each at Phase 3+ | **Commission** hero versions; self-draw alternates |
| Steam capsule / key art | 1–3 sizes | $10–350 Fiverr tier; more for pro key-art studios[^57^] | Not advisable as learner work | **Commission** — highest-ROI art spend |
| Backgrounds | 5–10 | $100–300 each[^45^] | Phase 4 skill; 8–15 h each | Hybrid: AI-assisted self-production + selective commissions |

<!-- table src: dim07 ^43^ (card rates); dim07 ^44^ (custom per-card quotes); dim07 ^45^ (Fiverr anime tiers, backgrounds); dim10 ^51^ (studio-tier character pricing); dim10 ^57^ (capsule art) -->

The allocation logic follows from what each asset *does*. Card art is high-volume and forgiving — Slay the Spire proved the genre tolerates, even charms with, rough card art — so it is the ideal learning substrate: every hour self-drawing a card is simultaneously an asset produced and a skill rep logged, and the placeholder-then-upgrade pass means nothing drawn early is wasted.[^49^] <!-- src: dim07 ^49^ --> UI and card frames reward a different property: they are seen constantly and must be stylistically consistent, which makes them excellent deliberate-practice targets (repetition of one visual system) and poor commission candidates (a freelancer's kit will drift from self-drawn card art). Capsule art inverts the logic entirely: it is the single image that decides Steam click-through, sits nowhere on the learning path's critical chain, and costs little — commissioning it is not defeat, it is the highest-ROI dollar in the art budget. Key characters sit between: commission 2–5 hero versions for marketing surfaces and as style anchors to study against, while self-drawn alternates become in-game portraits later. Commissioning discipline matters — find the style first, write short briefs with visual reference, split payments above $150; these practices come from a practitioner with 300+ commissions of experience.[^48^] <!-- src: dim07 ^48^ --> The "effective hourly rate" of self-production is trivially bad in cash terms ($60–250 of avoided cost for 5–8 hours), which is precisely why the decision should not be made on hourly-rate grounds: the skill compounds across every future asset, the game's identity becomes genuinely authored, and the process itself becomes marketing content (§7.4.1).[^43^][^45^] <!-- src: dim07 ^43^ --> <!-- src: dim07 ^45^ -->

## 7.3 The Artist-in-the-Loop AI Pipeline

### 7.3.1 The six-stage pipeline

The pipeline below is this chapter's operational core. Its design principles are evidence-backed: the AI pass operates *on the artist's own lines*, never in place of them; every AI output receives human overpaint; process documentation is retained as a copyright and community-trust asset; and text-only "slot machine" generation is quarantined to ideation mood boards whose output never ships unmodified.[^34^] <!-- src: dim06 ^34^ -->

| Stage | Human role (authorship) | AI / agent role | Tools | Exit artifact |
|---|---|---|---|---|
| **0. Governance & setup** | Selects licensed base models; trains style/character LoRAs on *own* art; pins toolchain versions | Agent audits license manifests; wires MCP connections | Animagine XL 4.0 or Illustrious XL; Kohya sd-scripts (10–30 imgs, rank 32–64, ~12 GB VRAM, 1–3 h); ComfyUI backend; Krita/ComfyUI/Blender MCP servers | License manifest; LoRA library; reproducible environment |
| **1. Human thumbnail** | Sketches composition thumbnails by hand in Krita | Agent reads canvas state, proposes composition variants in text; low-denoise img2img palette/mood exploration on *new layers only* | Krita + krita-codex-mcp (`krita_state`, `krita_preview`); ComfyUI MCP batch jobs | Chosen thumbnail; mood-board layers (never shipped raw) |
| **2. Human line art** | Draws full sketch and clean line art on dedicated layers — the copyright-bearing core | Optional: agent blocks complex props/perspective in 3D, exports depth/normal renders as control references | Krita (or CSP G-Pen later); Blender + mcp-for-blender for layout | Clean line-art layer stack |
| **3. AI-assisted ink/color** | Blocks rough colors; directs regions; selects/rejects variants (selection is documented authorship) | Control-guided generation conditioned on the human's line art; per-region prompts; seeded batch variants; metadata logging | krita-ai-diffusion (Live Painting, Refine, Regions); ControlNet Lineart/Anime-Lineart; IP-Adapter FaceID; character LoRA; ComfyUI MCP for batch/upscale | Candidate color passes in named layer groups; prompt/seed log |
| **4. Mandatory human overpaint** | Overpaints faces, hands, design-critical details, edges, color script; composites best passes | Agent does mechanical work only: selections, fills, palette swaps, correction filters | Krita native brushes; Krita MCP (`krita_edit`, `krita_paint_path`) | Final artwork with layered master |
| **5. Layered export + provenance** | Approves final asset; writes disclosure text | Agent exports runtime formats; assembles provenance pack | `krita_asset` PNG/tileset export; LayerDiffuse / OmniPSD / RunDiffusion Image-to-Layers for FG/BG separation; filesystem MCP for versioning | Game-ready assets + provenance pack (sketch, AI passes, overpaint, prompt/seed log, license manifest) |

<!-- table src: dim06 ^34^ ^15^ ^16^ ^17^ -->

Two design decisions deserve emphasis. First, **stage 4 is non-negotiable and load-bearing in three directions at once**: substantial human modification is what converts uncopyrightable AI output into protectable AI-assisted work (§7.4.1), it keeps the game's style coherent against the homogenization reviewers warn about, and it makes the work defensible in front of anime-core audiences (§7.5).[^35^] <!-- src: dim06 ^35^ --> Second, the pipeline assumes **per-artist calibration time**: practitioners report krita-ai-diffusion's regional prompts require real tuning, and successful users converge on SD1.5-class models with Line Art/Scribble control driven by their *own* drawing as the control image — budget weeks, not hours, for stage-3 fluency.[^17^] <!-- src: dim06 ^17^ --> Stage 1 is the *only* place pure txt2img is permitted, and even there its pixels never reach a shipped asset without passing through stages 2–4 — the formal quarantine separating "AI-augmented" from "slot machine." The agent's value concentrates in stages 3 and 5, where seeded batch execution, layer-group organization, upscaling, and metadata logging are exactly the mechanical, parallelizable work LLM agents do well — the Tier C pattern from Chapter 6 transplanted onto canvas operations.[^34^] <!-- src: dim06 ^34^ -->

### 7.3.2 The control stack: making AI follow the drawing

Four technologies carry stage 3. **ControlNet Lineart and Anime-Lineart** are the foundation: they generate finished images faithful to user-drawn line art and colorize lineart in multiple anime rendering styles, making the stage-2 drawing — not a text prompt — the primary control signal.[^18^][^19^] <!-- src: dim06 ^18^ --> <!-- src: dim06 ^19^ --> **IP-Adapter FaceID Plus v2** provides session-level character consistency, transferring a face from an approved reference sheet across angles.[^20^][^21^] <!-- src: dim06 ^20^ --> <!-- src: dim06 ^21^ --> For durable, production-wide identity, **Kohya-trained LoRAs** are the instrument: 10–30 captioned images, rank 32–64, ~12 GB VRAM for SDXL, 1–3 hours on a 24 GB card — and training on the studio's *own* approved art sidesteps third-party training-data ethics while producing the cleanest provenance story.[^22^][^23^] <!-- src: dim06 ^22^ --> <!-- src: dim06 ^23^ --> Finally, **layered output** closes the gap between flat AI images and professional game files: LayerDiffuse generates native transparency and coherent foreground/background pairs from SDXL checkpoints, while OmniPSD and RunDiffusion's Image-to-Layers push toward text-to-PSD and image-decomposition workflows.[^24^][^25^][^27^] <!-- src: dim06 ^24^ --> <!-- src: dim06 ^25^ --> <!-- src: dim06 ^27^ --> Paints-UNDO — trained on human painting *process* rather than final images — is research-grade today but philosophically on-mission, worth watching as stroke-level co-production matures.[^28^] <!-- src: dim06 ^28^ -->

### 7.3.3 MCP integration: one agent harness, two studios

The MCP layer is where this pipeline and Chapter 6's coding workflow share infrastructure: the same agent harness that edits Godot scene trees can drive canvas operations and diffusion batch jobs, so every hour invested in agent tooling compounds across both disciplines. Three Krita MCP servers exist in 2026 with materially different designs: `krita-codex-mcp` (Windows-first, authenticated loopback, painting through Krita's *native* brush engine via pressure-aware `Node.paintLine`, plus game-oriented asset export), `nanayax3/krita-mcp` (cross-platform, MIT, but paints by direct pixel manipulation — a fidelity-for-reliability trade), and `krita-canvas-mcp` (LibKis wrapper with a closed-loop stroke-prediction agent).[^3^][^4^][^5^] <!-- src: dim06 ^3^ --> <!-- src: dim06 ^4^ --> <!-- src: dim06 ^5^ --> All three deliver the critical property: the human sees every agent action live on canvas and can undo it. ComfyUI is the most mature agent-controllable diffusion backend, exposing its JSON workflow format over HTTP with MCP wrappers ranging from node-by-node workflow builders to 108-tool agent panels — an LLM can parametrize and execute curated ControlNet/IP-Adapter/LoRA workflows without the artist leaving Krita.[^11^][^12^][^13^] <!-- src: dim06 ^11^ --> <!-- src: dim06 ^12^ --> <!-- src: dim06 ^13^ --> Blender MCP is the weak link: it works for layout blocking, but its bridge architecture makes long operation chains slow, generated node graphs brittle across Blender versions, and rigging "not realistically drivable" — treat it as a stage-2 reference generator, and always save before letting `execute_blender_code` run.[^1^][^2^] <!-- src: dim06 ^1^ --> <!-- src: dim06 ^2^ --> All community MCP servers are individually maintained: pin versions and keep a manual fallback.

### 7.3.4 Model licensing: a legal decision before an aesthetic one

For a commercial anime-styled product, base-model selection is a licensing audit first. **Animagine XL 4.0** (CreativeML Open RAIL++-M, retrained from SDXL 1.0 on anime data) is the clean-license default; **Illustrious XL** (Fair AI Public License 1.0-SD) permits commercial use of *generated images* while forbidding monetizing the model itself as a service — both viable for this project's use pattern.[^29^][^30^] <!-- src: dim06 ^29^ --> <!-- src: dim06 ^30^ --> **NoobAI XL carries a commercial prohibition on the model and its derivatives — the classic license trap** — and Pony Diffusion V6 XL bans monetized inference hosting without written permission; both are off-limits for a commercial pipeline regardless of quality or LoRA ecosystems.[^31^][^32^] <!-- src: dim06 ^31^ --> <!-- src: dim06 ^32^ --> Merged checkpoints inherit the *most restrictive* parent license, so every checkpoint and merge used in production gets its license file archived into the stage-0 manifest — a fitting first audit task for the MCP harness itself.

## 7.4 "Draw First, AI Second" — Learning-Safe = Legally-Safe

### 7.4.1 Human authorship is the copyright; the evidence is the marketing

The legal ground is settled. The Supreme Court's March 2026 denial of certiorari in *Thaler v. Perlmutter* leaves the human-authorship requirement intact: purely AI-generated output is uncopyrightable — competitors could legally copy it — and prompts alone, however detailed, confer no authorship, functioning "more like instructions to a commissioned artist."[^44^][^43^] <!-- src: dim06 ^44^ --> <!-- src: dim06 ^43^ --> What *is* protectable is AI-assisted work to the extent of documented human creative contribution — selection, arrangement, modification, overpainting — with the first AI-assisted image registration granted in January 2025 and registration requiring disclosure of non-de-minimis AI content.[^45^][^46^] <!-- src: dim06 ^45^ --> <!-- src: dim06 ^46^ --> This is the strongest legal argument for the §7.3 pipeline: stages 1, 2, and 4 are precisely the activities that convert uncopyrightable generations into protectable assets, and the stage-5 provenance pack is the evidence. The same files serve Steam's January 2026 disclosure regime — player-consumed AI-assisted art should be disclosed in the conservative reading, while AI dev tools are exempt; guidance recommends keeping the original AI output, revision history, and final version, since no bright-line human-edit threshold exists.[^38^][^39^][^41^] <!-- src: dim06 ^38^ --> <!-- src: dim06 ^39^ --> <!-- src: dim06 ^41^ --> Disclosure carries measurable stigma (one analysis found disclosing games average 53% fewer reviews), so the mitigation is transparency-forward framing rather than concealment: the documented indie visual novel that published prompt logs, revision histories, and an ethics manifesto recovered from an AI backlash to triple its sales projection.[^42^][^36^] <!-- src: dim06 ^42^ --> <!-- src: dim06 ^36^ --> And because the provenance pack is inherently visual — .kra files, timelapses, before/after overpaint comparisons — it doubles as devlog content. The anti-accusation defense and the marketing asset are the same folder.

### 7.4.2 AI as tutor, never as ghost-drawer

During Phases 0–3 the rule is absolute: **AI never draws what you are supposed to be learning to draw**. MIT Media Lab's EEG study found that participants who relied on AI showed the lowest neural engagement and couldn't recall their own output, while those who worked independently *first* and used AI *second* retained strong engagement — augmentation works once the skill is encoded, which is why stage-3-style AI assistance is deferred to Phase 4.[^36^][^37^][^38^] <!-- src: dim07 ^36^ --> <!-- src: dim07 ^37^ --> <!-- src: dim07 ^38^ --> Art-education literature independently converges on the same architecture — AI as ideation and critique layer around manual studio practice, not a replacement for it.[^39^] <!-- src: dim07 ^39^ --> What AI *should* do daily is tutor: vision-LLM critique of finished drawings against a fixed rubric (composition, value, line quality, proportion) is a practitioner-validated feedback loop that fills the gap between weekly human critiques — calibrated monthly against human feedback, since automated critique is a second opinion, not a verdict.[^33^][^35^][^42^] <!-- src: dim07 ^33^ --> <!-- src: dim07 ^35^ --> <!-- src: dim07 ^42^ --> The second legitimate use is reference generation: ControlNet/OpenPose (DWPose) and posable 3D tools like VRoid generate *what to study* — custom pose sheets copied by hand — with the caveat that AI-generated anatomy can propagate errors and should be mixed with photo reference from Quickposes or Line of Action.[^40^][^41^][^25^] <!-- src: dim07 ^40^ --> <!-- src: dim07 ^41^ --> <!-- src: dim07 ^25^ -->

## 7.5 Community and Japanese-Market Sensibilities

An anime-styled commercial game operates in the community with the most developed and most hostile norms around generative AI, and those norms are design constraints, not PR afterthoughts. The backlash history is structural: the 2022 NovelAI/Mimic episode drove Pixiv to add AI-filtering tags and pushed at least one Japanese artist to post layer screenshots to disprove AI-use accusations — the direct ancestor of this project's provenance-pack policy.[^48^] <!-- src: dim06 ^48^ --> Pixiv's May 2023 terms revision prohibits repeatedly posting works imitating a specific creator's style; the 2025 "Ghiblification" trend recirculated Miyazaki's "insult to life itself" condemnation; X's AI-scraping terms triggered a Japanese illustrator exodus; and January 2026 saw the launch of TEGAKI, a human-only platform with process-verification approvals.[^49^][^50^][^51^][^52^] <!-- src: dim06 ^49^ --> <!-- src: dim06 ^50^ --> <!-- src: dim06 ^51^ --> <!-- src: dim06 ^52^ --> The operational rules follow directly: **never** train on or prompt for a named living artist's style; prefer models and LoRAs trained on own or opt-in data (which the §7.3.2 self-trained LoRA strategy already enforces); disclose visibly and frame it as craft; and retain process evidence because accusation culture is a when, not an if.

The constructive side of community is the feedback loop that makes the learning plan work. The weekly cadence: post studies to one subreddit (r/learntodraw, r/ArtFundamentals) plus one Discord (Drawabox's homework-critique community, Proko's peer-review community, or Anime Art Academy's pro-corrected Discord); use monthly challenges — Inktober, OC-tober, Six Fanarts — as external forcing functions; and treat Pixiv, English-friendly for over a decade, as the long-term portfolio presence in the target style's home market.[^2^][^50^][^51^][^53^] <!-- src: dim07 ^2^ --> <!-- src: dim07 ^50^ --> <!-- src: dim07 ^51^ --> <!-- src: dim07 ^53^ --> Timed-practice communities like Quickposes supply the daily gesture habit.[^52^] <!-- src: dim07 ^52^ --> This loop is where the chapter's two halves fuse: the artist who posts a timelapse of a card illustration moving from thumbnail to hand-drawn line art to AI-assisted color to final overpaint is simultaneously practicing in public, building the game's audience a year before launch, and manufacturing the provenance evidence the 2026 legal and platform regimes demand. The driver stays in the seat — and the dashcam footage sells the car.

# 8. ML and Optimization Feature Roadmap

The defensible advantage a math-optimization/ML-fluent team holds in this genre is not flashy runtime AI — it is compressing the design iteration loop. Balancing is the single highest-labor, highest-risk activity in deckbuilder development; MegaCrit runs Slay the Spire 2's Early Access on telemetry-fed weekly balance patches, and even that cadence did not protect them from a review-bombing ([dim08, E1.6]). A 1–3 person team cannot out-playtest the market leader, but it can out-compute them: a headless simulator feeding evolutionary balance search, agent-based regression, and telemetry-trained win models turns weeks of manual playtesting into an overnight batch job, and yields two player-facing differentiators (a run-strength coach and pick recommendations) as byproducts. This chapter specifies what to build, in what order, and — just as important — what to refuse to build. Chapter 9 schedules the Tier 1 items into phases; here we establish feasibility and the rationale for each cut.
<!-- src: dim08 ^E1.6^ ; dim08 synthesis -->

## 8.1 The Keystone Artifact: Headless Simulator

Everything in this roadmap hangs on one artifact: a **pure-logic reimplementation of combat and map decisions, runnable without rendering**. A deckbuilder is structurally ideal for this — the game is a discrete, deterministic-given-seed state machine with a tiny action space, so simulation throughput is limited only by how cleanly you separate rules from presentation. In Godot, that means a shared GDScript/C# module with no node tree dependencies; card effects, relic hooks, and enemy intents operate on a serializable state struct. The engineering discipline required (data-driven cards, seeded RNG) is the same discipline Chapter 5's architecture (§5.2.1) already mandates, so the simulator is nearly free as a byproduct of good factoring — and it is the keystone: autoplay bots, balance search, and regression testing all consume it ([dim08, E4.2]).
<!-- src: dim08 ^E4.2^ ; cross-verification item 9 -->

The performance target is **≥1,000 complete games per second per core** with a heuristic bot, and this is realistic rather than aspirational: self-play PPO agents for CCG battling already "play many entire battles per second," and reference architectures for Slay the Spire specifically — a DQN-micro/NN-macro stack that beat the game over 100 times, plus ClawTheSpire's exhaustive combat solver paired with a lightweight strategic advisor — demonstrate the hybrid pattern to copy ([dim08, E4.3])([dim08, E4.4]). Do not start with deep RL. Start with a greedy/MCTS-lite policy that scores states by expected HP loss and deck tempo; throughput matters more than superhuman skill for balance testing, because thousands of mediocre games beat a few brilliant ones for statistical power. Reserve RL (Godot RL Agents gives a Stable Baselines3/RLlib interface with ONNX export at ~12k interactions/sec on 4 cores) for the case where heuristic bots demonstrably miss degenerate strategies ([dim08, E6.1])([dim08, E4.3]). Budget 2–6 weeks for simulator plus bot. Every week invested here pays back across F2–F5; every week spent on ML before this exists is wasted, because without a fast resettable environment, training costs dwarf any QA savings ([dim08, E4.2]).
<!-- src: dim08 ^E4.3^ ; dim08 ^E4.4^ ; dim08 ^E6.1^ ; dim08 ^E4.2^ -->

## 8.2 Tiered Feature List

| Tier | Feature | Effort | Impact |
|---|---|---|---|
| 1 | F1: Headless simulator + heuristic/MCTS-lite autoplay bot | 2–6 wks | Unlocks everything; QA at machine speed |
| 1 | F2: Multi-objective evolutionary / MAP-Elites balance search | 2–4 wks (post-F1) | Overnight balance iteration; finds degenerate combos pre-launch |
| 1 | F3: Agent-based balance regression suite | 1–2 wks (post-F1) | Catches balance bugs ~5× faster than human testing; patch safety |
| 1 | F4: Dual-write telemetry (GameAnalytics + Parquet/DuckDB) | 1 wk | Dataset for F5–F7; descriptive analytics from day one |
| 2 | F5: XGBoost run-strength / win-probability model | 2–3 wks | Balance analytics 2.0; powers run coach + pick recommendations |
| 2 | F6: ASP/CP-SAT constraint-based content generation | 1–3 wks | Dead-pick-free offers/shops/encounters; zero training data |
| 2 | F7: Opt-in, visible difficulty adaptation | 1 wk (post-F5) | Accessibility without hidden-DDA trust damage |
| 3 | F8: Batch LLM localization QA + authoring assist | days | 40–60% writing/QA time savings; no runtime surface |
| 3 | F9: LLM narrated post-run summaries | 1–2 wks | Shareable marketing artifact at ~$0.0001–0.001/run |

<!-- table src: dim08 -->

The table's shape is the argument: impact is concentrated in the upper-left, low-effort quadrant, and every high-impact item routes through F1. Tier 1 is not a menu — it is a dependency chain (simulator → search/regression, telemetry → models), which is why Chapter 9 front-loads it into the earliest phases. Tier 2 items are deliberately deferred to Early Access not because they are hard but because their training data improves with real player telemetry; F5 trained on simulator data alone is a strong prior, fine-tuned into a better one. Tier 3 exists because batch LLM jobs are cheap and safe, but note they contribute marketing and cost savings, not core-game defensibility. The dashed line in the positioning chart below is the real finding of this chapter: nothing worth building requires deep learning, and nothing requiring deep learning is worth building at this team size.

![Effort vs. impact positioning of candidate ML/optimization features](images/sec08_effort_impact.png)

*Source: author's effort/impact assessment; feature evidence per dim08 (E1–E7)*

**Tier 1 sketches.** F2 uses the simulator as a fitness function: evolve card stat-blocks and enemy encounters with NSGA-II-style multi-objective search — fairness (win-rate spread across archetypes near 50%) traded against excitement (game-length variance, comeback frequency), the exact objective framing that produced decks rivaling commercial designs at GECCO 2016 ([dim08, E1.1]). MAP-Elites is arguably the better fit than single-optimum evolution: behavioral descriptors (archetype, skill-intensity, cost curve) yield an *archive* of diverse viable designs rather than one optimum, and QD methods are proven on Hearthstone deck spaces ([dim08, E1.4]). Run it nightly on spare cores and review the Pareto front each morning — mixed-initiative tools measurably improve designer output, and with a 1–3 person team you are the tool's only user, so UX cost is nil ([dim08, E2.5]). F3 is a fixed suite of ~10k simulated runs per build across a seed grid: diff win-rate and HP-loss distributions against the baseline build and flag cards whose pick-win delta shifts past threshold — the same per-card pick/win delta metric community trackers already publish for StS2 ([dim08, E1.7]). Curiosity-driven agents found collision bugs five times faster than human testers in controlled work; in a discrete card game the equivalent regression harness is far simpler ([dim08, E4.1]). F4 dual-writes events (card offered/picked/skipped, floor reached, damage per encounter, build version) to GameAnalytics' free tier for dashboards and to your own NDJSON→Parquet/DuckDB store for ML, because free dashboards do not expose the raw event access your models need ([dim08, E6.3]).
<!-- src: dim08 ^E1.1^ ; dim08 ^E1.4^ ; dim08 ^E2.5^ ; dim08 ^E1.7^ ; dim08 ^E4.1^ ; dim08 ^E6.3^ -->

**Tier 2 sketches.** F5 is gradient-boosted trees (XGBoost/LightGBM) over a feature vector of one-hot deck composition (optionally SVD-embedded), relics, act/floor, HP, gold, and ascension. The precedent is direct: XGBoost predicts StS run outcomes at 72.86% accuracy against a 61% baseline, and floor-level modeling on 126k runs shows win probability becoming reliably separable by ~floor 35 ([dim08, E3.3]). One model powers three features: context-conditioned balance analytics (strictly better than the community trackers' raw deltas), a chess.com-style post-run "eval bar" coach — "win probability peaked at 78% at floor 22; skipping the shop cost ~9%" — which community mods already do *outside* the game, and EA-with-NN-fitness pick recommendations conditioned on the player's current deck ([dim08, E5.1])([dim08, E5.3]). Deploy via ONNX Runtime on desktop, or export the GBM as plain trees in GDScript — deep learning is unnecessary; across churn and win-prediction literature, gains come from labels and features, not fancy models ([dim08, E6.2])([dim08, E7.5]). F6 encodes design constraints declaratively — energy-curve coverage, synergy prerequisites, rarity distribution, no-dead-pick guarantees — and lets CP-SAT or ASP generate reward sets, shop inventories, and encounter tables; solver-based PCG is commercially proven, needs zero training data, and is deterministic and debuggable ([dim08, E2.2]). F7 uses F5 to detect struggling players and offer *visible* assists: the DDA literature is unambiguous that adaptation improves experience but hidden ramping lowers perceived control, so make it a disclosed toggle, never silent rubber-banding ([dim08, E3.1]).
<!-- src: dim08 ^E3.3^ ; dim08 ^E5.1^ ; dim08 ^E5.3^ ; dim08 ^E6.2^ ; dim08 ^E7.5^ ; dim08 ^E2.2^ ; dim08 ^E3.1^ -->

**Tier 3 sketches.** F8 and F9 share a rule: LLMs narrate, they never judge. Static card-synergy and game-rule reasoning is a documented LLM weakness, so all numbers in a run summary come from F5's model; the LLM only verbalizes structured run stats under a strict prompt template with cached responses, per-day budget caps, and template fallback — landing at roughly $0.0001–0.001 per run ([dim08, E5.2])([dim08, E6.4]). Localization QA is the lowest-risk LLM use in the industry: automated pre-screening of translations for terminology consistency and text overflow, with humans reviewing only flagged strings — high-ROI for a text-dense game with hundreds of cards across languages ([dim08, E6.5]).

**Explicitly not worth it.** Four temptations, four refusals. (1) *Generative ML trained on your own ~300-card corpus*: PCGML's own survey flags small-data learning as an open problem, and learned card generators without a simulation loop produce creative but unbalanced, unplayable cards — use search and constraints for generation, ML only as critic ([dim08, E2.1])([dim08, E2.3])([dim08, E7.1]). (2) *RL trained inside the full engine or bought as vendor playtesting SaaS*: without a headless resettable build, training costs dwarf QA savings, and vendor engagements quote €40K–€200K ([dim08, E7.2])([dim08, E4.2]). (3) *LLM playtesters*: a full StS2 run costs ~8M tokens through an MCP harness — three to four orders of magnitude more expensive per evaluation than simulator bots, and worse at rule reasoning ([dim08, E4.4])([dim08, E5.2]). (4) *Real-time LLM NPCs and hidden DDA*: latency budgets, jailbreak red-teaming, disclosure, and consistency burdens for a strategy audience that punishes perceived unfairness — low impact, high risk, skip both ([dim08, E7.4]).
<!-- src: dim08 ^E2.1^ ; dim08 ^E2.3^ ; dim08 ^E7.1^ ; dim08 ^E7.2^ ; dim08 ^E4.2^ ; dim08 ^E4.4^ ; dim08 ^E5.2^ ; dim08 ^E7.4^ -->

## 8.3 ML as Marketing Hook and EA Armor

The roadmap's value is triple: engineering leverage, marketing identity, and community armor. On identity: roughly 314 roguelike deckbuilders ship on Steam in 2026, up ~93% year over year, and documented "StS-clone fatigue" means every breakout of the genre had a one-sentence mechanical hook [^35^][^36^][^39^]. "A deckbuilder balanced by evolutionary search over millions of simulated runs, with a post-run coach that shows you exactly where your run died" is a one-sentence hook that competitors cannot copy without the same skill stack — anime styling attracts the audience, but the ML process is the differentiator, and it only works as a hook if it ships as *visible* features (the coach, the recommendations, the published data), not backend plumbing. Devlogs showing Pareto fronts of card designs and bot-discovered infinite combos are content marketing that a non-technical indie literally cannot produce.
<!-- src: dim01 ^35^ ; dim01 ^36^ ; dim01 ^39^ ; insight 2 -->

On armor: the genre's most beloved studio was review-bombed from ~97% positive to Mostly Negative in recent reviews within weeks of its first EA balance patch, and partially reverted the changes [^7^]. Balance backlash is the #1 documented post-launch failure mode for this exact genre, and the mitigation is procedural, not rhetorical: every patch is pre-validated against thousands of bot runs (F3), every nerf ships with simulator and telemetry evidence attached (F4/F5), and beta branches absorb the experimentation. When players can see that "Card X's pick-vs-skip win delta was +12% across 40k simulated and 8k real runs" — the same metric format community trackers have already trained the audience to read ([dim08, E1.7]) — a balance patch stops being a developer's opinion and becomes a reproducible measurement. MegaCrit runs descriptive telemetry and hand-tuning ([dim08, E1.6]); a tiny team that pairs telemetry with automated search is not imitating the leader's process but leapfrogging it, and saying so, with data, is both the marketing message and the shield.
<!-- src: dim10 ^7^ ; dim08 ^E1.7^ ; dim08 ^E1.6^ ; insight 7 -->

# 9. Production Plan: Roadmap, Budget, Team and Risks

This chapter converts the preceding analysis into an executable plan with explicit kill criteria. The recommendation up front: **adopt Scenario A (part-time solo, day job retained) as the default plan, with pre-committed upgrade triggers into Scenario B, and treat Scenario C as a funding-contingent option only.** The reason is arithmetic, not caution for its own sake. Solo indie budgets are dominated by opportunity cost rather than cash — Stardew Valley consumed ~4.5 years and $200–300k in foregone salary; Balatro's 2.5-year solo build cost mostly a paused IT career.[^12^][^9^] <!-- src: dim10 ^12^ --><!-- src: dim10 ^9^ --> The genre's defining hits were all built by one-to-two-person cores over 2.5–3+ years — Slay the Spire by two ex-tech developers over ~3.3 years including 14 months of Early Access, Wildfrost by a two-person duo over ~3 years, Chrono Ark by a small anime-focused studio across ~4.5 years of EA.[^1^][^16^][^23^] <!-- src: dim10 ^1^ --><!-- src: dim10 ^16^ --><!-- src: dim10 ^23^ --> There is no evidence that spending faster buys success in this genre; there is substantial evidence that spending faster raises the break-even bar above what 91.5% of releases ever reach.

## 9.1 Scenario Planning

Three scenarios bracket the feasible space. All assume the same scope anchor from Chapters 2–8: ~3 acts, 2–4 playable characters, 200–300 cards, desktop-first Steam EA, SFW base with a severable adult cosmetic layer, AI-augmented development.

| Dimension | Scenario A: Part-time solo (recommended) | Scenario B: Full-time solo | Scenario C: 3-person team |
|---|---|---|---|
| Team | Lead engineer + contractors | Lead engineer + contractors | Engineer + artist + designer/2nd dev |
| Time to EA | 36–48 months | 24–30 months | 15–18 months |
| Cash budget | $8k–25k total | $15k–40k production | $120k–250k all-in |
| Real cost (incl. living) | ~$8k–25k (day job retained) | $85k–160k | $120k–250k (reduced founder salaries) |
| Break-even @ $15 price (conservative stress-test price) | <3,000 copies (hobby-viable) | 9,000–17,000 copies | 12,000–25,000+ copies |
| Precedent | Balatro (2.5 yrs, nights-and-weekends start)[^9^] | StS1 (2 yrs pre-EA + 14 mo EA)[^1^] | Wildfrost (2-person, ~2.5 yrs full dev)[^16^] |
| Dominant risk | Burnout / staleness over long arc | Financial runway; break-even above the $100k-gross tier | Burn rate; requires publisher, Kickstarter, or savings |
| Funding requirement | None | Savings or contracting fallback | Publisher advance or crowdfunding |
| Verdict | **Default plan** | Upgrade path once gates are met | Only with external funding secured |

<!-- src: dim10 ^9^ --><!-- src: dim10 ^1^ --><!-- src: dim10 ^16^ -->

**Analysis.** The table encodes a deliberately asymmetric bet. Scenario A caps worst-case loss at roughly $25k in cash and some evenings, while preserving full access to the upside distribution; Scenario B's true cost of $85–160k requires 9,000–17,000 copies at $15 (net of Steam's 30% and ~12% refunds/returns assumptions) merely to break even — a sales tier that only ~8.5% of 2025's Steam releases reached at the $100k-gross level.[^28^][^65^] <!-- src: dim10 ^28^ --><!-- src: dim10 ^65^ --> Scenario C compresses the calendar by roughly half but at a burn rate that is only rational with external funding, and it inherits the finding that EA revenue is front-loaded — the median 1.0 month earns just 40% of the EA launch month, so a fast but weak launch cannot be rescued later.[^31^] <!-- src: dim10 ^31^ --> The correct reading of Scenario B is therefore not "the serious option" but "the option you earn": the trigger is hitting the Phase 2 wishlist gate (Section 9.2) plus 18 months of personal runway, at which point full-time conversion accelerates an already-validated project rather than gambling on an unvalidated one. Balatro's trajectory — hobby project, full-time only in the final year, a deliberate two-month pause in 2022 — is the operational template for A.[^10^][^11^] <!-- src: dim10 ^10^ --><!-- src: dim10 ^11^ -->

![Scenario comparison: time to EA, real cost, and break-even copies for the three team scenarios](images/ch09_scenario_comparison.png)

*Source: dim10 scenario data (^1^ ^9^ ^16^ ^28^ ^65^)*

### 9.1.2 Market reality check

Every scenario must be planned against base rates, not aspirations. Of the ~41,000 games released on Steam in a recent three-year window, 76.5% grossed under $5,000 lifetime; only 5.6% exceeded $200k; of 2025's roughly 20,000 releases, only ~8.5% reached $100k gross — down from ~31% in 2020.[^26^][^27^][^28^] <!-- src: dim10 ^26^ --><!-- src: dim10 ^27^ --><!-- src: dim10 ^28^ --> The deckbuilder subgenre specifically punishes hookless entries: Bramble Royale, from a developer whose prior franchise had earned $1.1M+, launched with 4,117 wishlists and grossed $8,049 in week one because it lacked a marketable hook and ranked around #50 among deckbuilders in Next Fest.[^30^] <!-- src: dim10 ^30^ --> A plausible year-1 outcome of $60–150k for this project exists only conditional on the wishlist gates below being met — 7,000–10,000 wishlists at the empirical 0.10–0.15x week-1 conversion yields roughly 700–1,500 week-1 sales and the algorithmic visibility that compounds from there.[^25^][^27^] <!-- src: dim09 ^25^ --><!-- src: dim09 ^27^ --> The plan's discipline is therefore: never scale spending ahead of validated wishlist demand, and remember that second games from the same team sell ~40% better than first games — a shipped Scenario A title is an appreciating asset even in its median outcome.[^29^] <!-- src: dim10 ^29^ -->

## 9.2 Phased Roadmap

The roadmap below is Scenario A's 36-month spine (Phases 2–3 compress in Scenarios B/C). Each phase has hard exit criteria — Chapter 4's wishlist gates become go/no-go decisions here, not aspirations. Solo estimates carry a documented ~3x planning multiplier from context-switching across code, art, writing, and marketing; the phase lengths already include that buffer.[^34^] <!-- src: dim10 ^34^ -->

| Phase | Months | Key milestones | Exit criteria (go/no-go gates) |
|---|---|---|---|
| **Phase 0 — Foundation** | 0–3 | Engine locked (Godot 4.x, no mid-project switches); headless combat simulator v0 running thousands of seeded runs/sec; content-gated cosmetic architecture (SFW/NSFW asset separation via feature flags); art curriculum started (Drawabox fundamentals); capsule commission brief drafted | Simulator reproduces core combat loop headlessly; cosmetic flag system proven with a test asset; engine decision frozen. **No-go:** if simulator throughput is inadequate, descope ML features before writing more game code |
| **Phase 1 — Vertical slice** | 3–12 | 30–50 cards, 1 character, 1 act playable end-to-end; autoplay bot v1; Steam page live ≥12 months pre-launch with commissioned capsule; public demo; zh-Hans store-page localization | **1,000 wishlists within 90 days of page + demo launch, and in any case by T-6 months before EA.** Demo→wishlist conversion ≥15% (roguelike median band). Simulator-driven win-rate telemetry flowing for every card |
| **Phase 2 — Content build-out** | 12–24 | 150–200 cards, 2–3 characters, acts 2–3; evolutionary balance search in the weekly loop; Steam Next Fest (demo live 2–4 months prior); creator outreach from page launch, keys out 3–4 weeks pre-launch | **5,000–8,000 wishlists** (floor → Silver tier). **Kickstarter decision point:** run only if SFW-only campaign, wishlists ≥5k, $20–40k goal for finishing funds. **No-go:** below 5k post-Fest, extend Phase 2 or restart positioning — do not launch |
| **Phase 3 — EA launch & live cadence** | 24–36 | $19.99–24.99 EA launch, 10–15% launch discount; biweekly update cadence on beta branches; undated public roadmap; telemetry-validated balance notes; DLC plan (adult cosmetics off-Steam); mobile port decision deferred | EA review score ≥85% after first balance patch; week-1 sales ≥700 (at 7k wishlists); **mobile port only after** 1.0 and proven PC revenue; **DLC only after** base game sustains positive sentiment |

<!-- table src: dim10 dim09 -->

**Phase 0 analysis.** Three months is aggressive but the deliverables are deliberately load-bearing rather than decorative. The headless simulator is the keystone artifact: deckbuilder logic is a discrete, cheap-to-simulate state machine, and practitioner guidance is blunt — do not invest in automated playtesting without a fast, resettable headless build, because training costs otherwise dwarf any QA savings; the €40k–200k vendor route is irrelevant precisely because the simulator doubles as the balance-search engine.([dim08, E7.2]) <!-- src: dim08 E7.2 --> The cosmetic-gating architecture must land here because it is a day-one engineering requirement, not a launch-time decision: Steam has banned post-launch NSFW content via updates to already-reviewed games, forcing adult content into separately reviewed DLC or off-platform patches, and retrofitting SFW/NSFW asset separation costs multiples of designing it in.[^16^] <!-- src: dim09 ^16^ --> Starting the art curriculum in month 0 exploits the fact that a 12–24-month learning curve (Drawabox alone runs 5 months to 2 years) fits inside the pre-EA window, so self-drawn card frames and UI become placeholder-then-improve learning deliverables while commissioned key art covers marketing surfaces — Slay the Spire shipped to 1.5M copies with placeholder-tier art.[^1^][^4^] <!-- src: dim07 ^1^ --><!-- src: dim10 ^4^ -->

**Phase 1 analysis.** The 1,000-wishlist gate within 90 days is the first honest market test, and it is cheap: it costs a commissioned capsule, a demo, and nine months of part-time work, not a launch. Steam page live ≥12 months before EA matters because Next Fest amplifies existing audiences rather than creating them — games entering with under 1,000 wishlists gained a median of only 322 in February 2026, while demos launched months before the fest earned ~2.5x the median.[^39^] <!-- src: dim10 ^39^ --> Autoplay bot v1 belongs here because evolutionary deck/card search is proven against exactly this architecture — coevolving agents and decks surfaces degenerate strategies before players do, and per-card pick-vs-skip win-rate telemetry is the genre's de facto balance metric.([dim08, E1.3])([dim08, E1.7]) <!-- src: dim08 E1.3 --><!-- src: dim08 E1.7 --> Getting strangers playtesting in the first half of development is a convergent postmortem lesson; Phase 1's demo is that discipline institutionalized.[^33^] <!-- src: dim10 ^33^ -->

**Phase 2 analysis.** This is the phase where the plan spends its one irreplaceable asset: a game gets exactly one Steam Next Fest. Timing follows the evidence — demo live 2–4 months before the fest, launch 1–3 months after, because entering below 1,000 wishlists wastes the amplifier and post-fest wishlists decay.[^39^] <!-- src: dim09 ^30^ --> The 5,000–8,000 gate maps to the Bronze "minimum viable commercial launch" and Silver "solid indie launch" tiers; at the 0.10–0.15× wishlist-to-week-1 conversion band — where 0.10–0.11× is the conservative sub-band appropriate to a >$10 game — 8,000 wishlists ≈ ~800–1,200 week-1 sales (880 at the conservative sub-band) ≈ $10k–16k gross week one — survivable for Scenario A, a warning light for Scenario B.[^27^][^25^] <!-- src: dim09 ^27^ --><!-- src: dim09 ^25^ --> The Kickstarter decision is deliberately late and conditional: video-game campaigns average ~$68k with a ~35% success rate, realistic deckbuilder comps run $10–75k, and Kickstarter's May 2026 Stripe-driven adult-policy whiplash (campaigns frozen mid-funding) means the campaign page must be strictly SFW with zero adult presence — Kickstarter here is finishing funds and a marketing event, never runway.[^21^][^23^] <!-- src: dim09 ^21^ --><!-- src: dim09 ^23^ -->

**Phase 3 analysis.** Treat the EA launch as THE launch: only 20% of 2025's EA graduates earned more in their 1.0 month than their EA month, so the "1.0 will redeem us" plan is statistically dead.[^31^] <!-- src: dim10 ^31^ --> Cadence discipline follows the Slay the Spire 2 lesson — MegaCrit, the genre's most beloved studio, was review-bombed from ~97% positive to Mostly Negative over a single balance pass that nerfed beloved card loops, then partially reverted; their countermeasures (undated roadmap items, 1–2 year EA horizon) should be adopted wholesale, plus beta branches for every balance change so players opt into turbulence.[^5^][^6^][^7^] <!-- src: dim10 ^5^ --><!-- src: dim10 ^6^ --><!-- src: dim10 ^7^ --> Biweekly rather than weekly updates are the evidence-based default for teams without regression-testing maturity — though this project's simulator-backed patch validation (every balance change tested against thousands of bot runs, published with data) is exactly the maturity that buys cadence safely.[^36^] <!-- src: dim10 ^36^ --> Community management is a real line item: budget 3–10 hours/week.[^35^][^36^] <!-- src: dim10 ^35^ --><!-- src: dim10 ^36^ --> The mobile port decision stays gated behind PC revenue because premium mobile only works with an established PC brand — Balatro's mobile success (~$21.3M gross) was sequenced after PC dominance, not parallel to it.[^9^] <!-- src: dim09 ^9^ -->

## 9.3 Budget Lines

Cash discipline follows one rule: spend only on what marketing surfaces or what the lead cannot learn in time. **Art is the biggest line and the biggest fork.** Fully outsourced 2D production for an indie PC title runs $15,000–$40,000 — and this project wants ~4 characters, ~40 enemies, and 200+ card illustrations, so the realistic full-outsource bill reaches $20–60k.[^51^][^52^] <!-- src: dim10 ^51^ --><!-- src: dim10 ^52^ --> The recommended hybrid caps art cash at **~$5k–10k**: commissioned capsule/key art and 2–5 main-character pieces ($250–$3,000 per polished character; anime sprite commissions on hobby markets run $20–100 with consistency risk), while the lead self-produces card frames, UI, and simple illustrations as the art-curriculum deliverable.[^53^] <!-- src: dim10 ^53^ --> Chapter 7's finding stands: anime audiences reward consistency, not AAA polish — Project Moon needed four illustrators for Ruina, which is precisely the labor intensity this hybrid strategy avoids buying.[^22^] <!-- src: dim10 ^22^ --> Avoid the $15–25/hr studio tier; hidden rework adds 40–60%.[^51^][^52^] <!-- src: dim10 ^51^ --><!-- src: dim10 ^52^ -->

**Music and audio: $3k–10k.** Mid-tier composers charge $150–300/minute; a deckbuilder needs 45–75 minutes of themes, so the honest ceiling is ~$7–22k fully commissioned — the budget option (licensed asset packs plus one commissioned theme with variations) lands at $1.5–3k and is correct for Phase 1.[^47^][^48^] <!-- src: dim10 ^47^ --><!-- src: dim10 ^48^ --> Audio should stay at 5–15% of total spend. **Localization: $1.5k–5k per language tier, zh-Hans first.** Deckbuilders are text-heavy (card text ×200+ pushes toward 15–30k words), so budget $4k–15k for 3–5 languages at $0.08–0.20/word; Simplified Chinese has outsized ROI — China delivered ~30% of Slay the Spire's sales — but Balatro's pre-1.0 withdrawal of inconsistent non-English languages is the quality warning.[^59^][^61^][^4^] <!-- src: dim10 ^59^ --><!-- src: dim10 ^61^ --><!-- src: dim10 ^4^ --> Build i18n from day one; localization engineering retrofits cost $5k–20k and Cobalt Core's endgame crunch trace directly to scheduling localization late.[^21^] <!-- src: dim10 ^21^ --> **Trailer and capsule: $300–4k.** Freelance indie trailer editing runs $199–300 at budget tier and $800–4,000 for a polished cinematic; capsules on Fiverr run $10–350.[^55^][^57^] <!-- src: dim10 ^55^ --><!-- src: dim10 ^57^ --> The capsule is the highest-ROI art spend in the entire budget — it decides the click before the trailer decides the wishlist — so commission it professionally even in the leanest scenario, and A/B it against the ≥1.2% CTR viability floor, with ≥4% as the target to aim for.[^34^][^33^] <!-- src: dim09 ^34^ --><!-- src: dim09 ^33^ --> **QA: $15–80/hr, spent late.** Entry testers run $15–25/hr, certification-experienced testers $45–80/hr; budget QA as a burst against the submission date rather than spread evenly — the simulator covers regression cheaply, so purchased QA buys human judgment, not coverage.[^63^] <!-- src: dim10 ^63^ --> Add the $100 Steam Direct fee, a $500–1,000 contingency per phase, and ~3 hrs/week of in-house content marketing treated as a byproduct of building (devlogs double as art-process evidence). Total Scenario A cash envelope: **$8k–25k, phased so no more than ~$3k is at risk before the Phase 1 wishlist gate is passed.**

## 9.4 Risk Register

Ten risks, ranked by severity-weighted likelihood. Mitigations are engineering and process controls, not hopes; every item maps to a phase gate above.

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| 1 | Market invisibility / no hook | Very High | Fatal | ML-balance hook marketed as identity; Steam page + demo live 12+ mo pre-launch; 5k–8k wishlist gates; one well-prepared Next Fest |
| 2 | Solo burnout | High | Fatal | Day job retained (Scenario A); LocalThunk-style permission to pause; ×3 schedule buffer; biweekly (not weekly) public cadence |
| 3 | Scope creep (cards/relics infinitely addable) | High | High | Fixed card budget per act; content-complete-by-milestone gates; undated public roadmap |
| 4 | Payment-processor policy shock hits adult layer | Medium-High | High | Steam build strictly SFW; adult cosmetics severable by architecture (Phase 0 feature flags); off-Steam DLC only; never in mobile/console SKUs |
| 5 | EA balance backlash (StS2 pattern) | Medium-High | High | Beta branches for every balance patch; simulator-validated changes published with data; fast partial-revert playbook |
| 6 | Art bottleneck (engineer learning anime art) | High | Medium-High | Hybrid learn + commission; capsule/key art outsourced; locked reproducible style; StS placeholder-then-improve precedent |
| 7 | AI-art stigma / disclosure & copyright exposure | Medium | Medium | Human-first pipeline with retained process files; Steam AI disclosure handled; "draw first, AI second" rule |
| 8 | Localization rework / quality failure | Medium | Medium | i18n from day 1; store page localized first; zh-Hans phased by wishlist geography; LQA budgeted |
| 9 | EA launch treated as rehearsal (1.0 won't save it) | Medium | High | EA launch = the launch: full marketing, polished slice, wishlist base pre-built |
| 10 | Engine/tech pivot or mobile-port distraction | Low-Medium | High | Engine frozen in Phase 0 (StS2 lost ~2 yrs to its pivot); mobile deferred until post-1.0 proven revenue |

<!-- src: dim10 risk register §5 -->

**Analysis.** The register's center of gravity is items 1–2, and they interact: the leading project-killer is not market rejection but the developer — IGDA DSS 2023 shows the self-employed crunch most (75% of self-employed crunched more than twice in two years) and that crunch is largely self-imposed, while postmortem analysis identifies burnout around year one as the modal solo-project death.[^43^][^46^] <!-- src: dim10 ^43^ --><!-- src: dim10 ^46^ --> Scenario A is therefore itself a risk mitigation: keeping the day job converts the worst case from "lost savings and two years" to "slow hobby," which is precisely what makes LocalThunk's stop-when-drive-fades pacing survivable.[^11^] <!-- src: dim10 ^11^ --> Item 4 is the register's only exogenous shock: the July 2025 processor-driven delistings hit Steam and itch.io simultaneously, itch.io's paid NSFW tier remains unrestored, and Kickstarter's Stripe whiplash shows even mainstream crowdfunding is one policy email from freezing funds — hence the architectural answer (severability) rather than a platform bet.[^68^][^70^][^23^] <!-- src: dim10 ^68^ --><!-- src: dim10 ^70^ --><!-- src: dim09 ^23^ --> Item 7's mitigation is documented human creative contribution — process files satisfy the USCO human-authorship requirement and double as devlog marketing content. Items 5 and 9 share one root: EA players treat balance patches as betrayals and 1.0 as irrelevant, so the simulator-backed, data-published balance process is reputational armor during the riskiest phase, not merely a QA tool.[^7^][^31^] <!-- src: dim10 ^7^ --><!-- src: dim10 ^31^ -->

The plan now reduces to four decision points that Chapter 10 will sharpen into recommendations: **(1)** the Phase 1 gate — 1,000 wishlists in 90 days decides whether the hook is real; **(2)** the Phase 2 gate — 5,000–8,000 wishlists post-Next Fest decides EA launch versus repositioning, and triggers the Kickstarter option; **(3)** the Scenario A→B conversion trigger — gates passed plus 18 months of runway decides whether full-time is earned; **(4)** the Phase 3 gates — EA sentiment and revenue decide DLC investment and the mobile port, in that order. Everything else in this chapter is execution detail in service of reaching those four decisions with capital, health, and optionality intact — and those four gates fold directly into the ten decisions of Chapter 10.

# 10. Strategic Recommendations and Decision Points

Nine chapters of analysis collapse into ten decisions, each stated here as a default with a pre-committed reversal trigger. The pattern is deliberate: this plan spends aggressively only where spending buys information — capsule art, a public demo, wishlist gates — and stays conservative where spending raises the break-even bar: headcount, full-time conversion, publisher deals. Commit to the defaults now and execute Phase 0; revisit a decision only when its named trigger fires. A trigger that has not fired is not a discussion item, and re-litigating settled decisions is how 1–3 person teams burn the one resource they cannot raise — calendar time inside an open market window.

## 10.1 The Ten Decisions

### 10.1.1 Consolidated decision list with recommended defaults and reversal triggers

| # | Decision | Recommended default | Reversal trigger |
|---|---|---|---|
| 1 | **Engine** | Godot 4.x, GDScript-first, frozen in Phase 0 — the stack MegaCrit chose for this exact genre after being burned by both alternatives [^9^][^2^] | Switch to Unity 6 only before vertical-slice lock, and only if mobile IAP replaces premium as the model, the team grows past three, or console becomes a launch commitment [^15^][^60^][^72^]; a late-firing trigger buys a scoped Unity prototype evaluation, never a rewrite |
| 2 | **Pricing** | $19.99 at EA with a 10–15% launch discount; $24.99 reserved for 1.0 if content depth warrants [^36^][^3^][^5^] | Move to $24.99 at EA only if the demo demonstrably exceeds genre-median depth; never price below $15 — the 22.7%-vs-1.4% hit-rate gap swamps any elasticity gain [^36^] |
| 3 | **SFW/NSFW split** | Strictly SFW Steam base; adult cosmetics cosmetic-only, severable by architecture, shipped as separately reviewed DLC or off-platform patch via DLsite/adult publisher [^16^][^43^][^44^] | Move the adult layer on-Steam only once Valve's DLC review demonstrably accepts comparable anime cosmetic DLC; sever the layer to zero if adult payment rails collapse — the base game must succeed with it deleted [^35^][^40^] |
| 4 | **Funding** | Self-fund Scenario A ($8–25k cash); optional strictly-SFW Kickstarter ($20–40k goal) at T-6→T-3 as finishing funds plus amplification [^21^][^23^] | Kickstarter fires only at ≥5K wishlists with zero adult presence on page or rewards; any larger external round requires the decision-10 runway test [^23^][^27^] |
| 5 | **Hiring** | Stay 1–3; contractors only, for capsule/key art, music, and LQA bursts [^53^][^47^][^63^] | Add permanent headcount only after EA gates are passed and 18+ months of runway is funded; growth past three also triggers the decision-1 Unity re-evaluation [^60^] |
| 6 | **Mobile timing** | Fully SFW premium port at $4.99–9.99, 6–12 months after proven PC revenue; never the adult-content vehicle [^19^][^20^] | Accelerate into the PC momentum window only at Gold-tier traction (≥50K wishlists) — staggered ports forfeit most launch-window engagement [^22^][^27^]; defer indefinitely while PC revenue is unproven [^9^] |
| 7 | **AI disclosure posture** | Transparency-forward: disclose player-facing AI-assisted art (mandatory since January 2026; dev tools exempt), and publish the provenance pack as devlog content [^32^] | No reversal on disclosure itself; if stigma measurably costs reach (disclosing games average 53% fewer reviews), shift framing toward the human-authored process — documented transparency has recovered a backlash into tripled sales projections before [^42^][^36^] |
| 8 | **Art hybrid ratio** | Self-drawn card art, UI, and frames as the learning deliverable (placeholder-then-improve, per the StS precedent); commissioned capsule, key art, and 2–5 hero characters; cash cap ~$5–10k [^49^][^51^][^53^] | Shift card art toward commission if the Phase 3 velocity gate fails (per-card hours above plan at months 9–14); shift further in-house if measured velocity beats it [^14^] |
| 9 | **EA timing** | Launch only at ≥8K wishlists; 5–8K holds 1–2 months and re-runs the creator cycle; below 5K is a no-go; treat EA day as the only launch that matters [^27^][^25^][^31^] | No downward reversal — a sub-gate launch locks in a sub-$10K outcome that 1.0 will not rescue; the upward trigger (≥50K Gold) authorizes Scenario B conversion and accelerated mobile planning [^27^][^31^] |
| 10 | **Publisher vs self-publish** | Self-publish; retain IP and full revenue [^45^][^46^] | Sign only if the advance covers >12 months of runway, with IP assignment, perpetuity grants, and cross-collateralization as red lines; route the 18+ SKU to an adult-sector publisher if DLsite self-distribution underperforms [^19^][^32^] |

<!-- table src: dim04 ^9 ^2 ^15 ^60 ^72 ; dim01 ^36 ^43 ^44 ; dim09 ^3 ^5 ^16 ^21 ^23 ^27 ^25 ^45 ^46 ^19 ^9 ; dim02 ^35 ^40 ^32 ; dim03 ^19 ^20 ^22 ; dim05 ^32 ; dim06 ^42 ^36 ; dim07 ^49 ^14 ; dim10 ^31 ^51 ^53 ^47 ^63 -->

**Analysis.** The table's architecture matters more than any single row. Three decisions are structural and costly to reverse — engine (row 1), the severable SFW/NSFW architecture (row 3), and IP ownership via self-publishing (row 10) — so their triggers are strict and time-boxed: pre-vertical-slice, review-proven, runway-tested. Four are gate-sequenced commitments — funding, hiring, mobile timing, EA timing — where the plan's core discipline is never scaling spend ahead of validated wishlist demand: row 5 fires only after row 9's gate, and row 6 only after row 9's revenue. Two are posture decisions where the evidence punishes the cheap option — underpricing correlates with failure at 16:1, and concealment courts the anime community's accusation culture. The interaction to watch is rows 4 and 10: self-funding is the default precisely because publisher economics (20–50% post-recoup share; 42% of deals paying nothing until full recoup) price marketing help above what a gated launch already buys — the >12-month-runway threshold is the line where an advance stops purchasing speed and starts purchasing survival.[^45^][^46^]
<!-- src: dim09 ^45 ^46 -->

## 10.2 What Would Change This Plan

### 10.2.1 Signal triggers: wishlist gates missed, processor policy shifts, engine ecosystem shifts, personal runway changes

Four signals can invalidate plan assumptions; each has a monitoring cadence and a pre-committed response. Everything else is noise.

**Signal 1 — wishlist gates missed.** The gates are the plan's only demand sensor: 1,000 by T-6, 5,000 post-Next Fest, 8,000 at T-3.[^27^] A T-6 miss is a marketing problem with a built-in diagnostic: capsule CTR below 2% means fix the capsule, while ≥4% CTR with weak page conversion means fix the page — resolve it before any further spend.[^33^][^34^] A post-Fest miss below 5,000 is a positioning problem: do not launch. Bramble Royale documented the alternative — a proven developer with a prior $1.1M franchise launched at 4,117 wishlists and grossed $8,049 in week one for want of a hook.[^30^] The pre-committed response is to re-run the creator-and-demo cycle and re-enter the next fest window, consuming schedule rather than capital. The upside trigger runs the other way: ≥50,000 wishlists authorizes Scenario B conversion and accelerated mobile planning without waiting for EA revenue.[^27^]
<!-- src: dim09 ^27 ^33 ^34 ; dim10 ^30 -->

**Signal 2 — processor policy shifts.** This is the plan's only systemic exogenous risk, and it recurs: Steam's Rule 15 drove 150+ delistings in 2025, DLsite has survived on JCB and points since losing Visa/Mastercard in April 2024, and both SubscribeStar (March 2026) and Kickstarter (May 2026) rewrote or whipsawed policies under processor pressure within days.[^1^][^3^][^35^][^12^][^23^] Monitor quarterly: Rule 15 enforcement counts, DLsite's rail status, subscription-platform terms-of-service diffs, Kickstarter–Stripe relations. Two responses are pre-committed. If Valve's DLC review demonstrably accepts comparable anime cosmetic DLC, the adult layer moves on-platform at the next content window. If adult rails contract further — DLsite losing JCB, specialist storefronts freezing payouts — sever the adult layer to zero and keep shipping; the base game was architected to succeed with the layer deleted, which is the entire point of decision 3.[^16^] Platform diversity is not payment diversity; resilience means redundancy across the shared card-network chokepoint (cross-dimension Insight 5).
<!-- src: dim02 ^1 ^3 ^35 ; dim09 ^12 ^23 ^16 ; insight 5 -->

**Signal 3 — engine ecosystem shifts.** The engine bet is a momentum bet: Godot has passed Unity in jam usage, roughly doubles its Steam shipments yearly, and its 2025–26 mobile fixes brought shipped-title crash rates under 1%.[^12^][^13^][^25^] The asymmetry runs the other way as well — Unity's 5% Pro price increase effective January 2026 is the licensor's second monetization attempt in three years, which is precisely the trust differential that keeps Godot as the default.[^70^][^68^] Re-evaluate on two schedules: a standing check at each phase gate (mobile SDK bindings, console middleware pricing, MCP tooling parity) and an event-driven check if any decision-1 trigger fires. The binding discipline is timing: triggers are exercisable only before vertical-slice lock. Afterward, the correct response to a late-firing trigger is a scoped Unity prototype evaluation — never a mid-project rewrite, the mistake that consumed roughly two years of StS2's schedule before MegaCrit landed on Godot anyway.[^2^]
<!-- src: dim04 ^12 ^13 ^25 ^70 ^68 ^2 -->

**Signal 4 — personal runway changes.** The Scenario A→B conversion trigger is conjunctive: the Phase 2 gate passed *and* 18 months of personal runway secured; either alone is insufficient, because Scenario B's true cost of $85–160k requires a sales tier that ~91.5% of releases never reach.[^28^] A runway drop below 12 months triggers descope in a fixed order — cut act-3 content, then characters, never the simulator or the vertical slice, because the simulator is the mechanism that buys back calendar time. Burnout is treated as a runway event, not a character flaw: the modal solo-project death arrives around year one, self-employed developers crunch at the highest measured rates, and the pre-committed countermeasure is LocalThunk's explicit permission to pause — Balatro shipped after a deliberate two-month stop.[^46^][^43^][^11^] A revenue windfall — Kickstarter above goal, EA year-1 above $100k — converts to acceleration of the existing plan, never to scope growth; cards are infinitely addable, which is exactly why scope creep sits at risk #3 in the register.
<!-- src: dim10 ^28 ^46 ^43 ^11 -->

The plan's first irreversible commitments land within 90 days: freeze the engine, land the cosmetic-gating architecture, stand up the headless simulator, and log the first twenty hours of deliberate art practice. From there the calendar is subordinate to the gates — 1,000 wishlists, then 5,000, then 8,000 — and each gate is a decision the market makes rather than one the team agonizes over. The window itself is open on evidence, not optimism: post-StS2 halo demand, pre-saturation supply, and a monetization envelope already validated at Karryn's Prison scale by this exact product shape.[^3^][^35^][^43^] A 1–3 person team that arrives in 2028–2029 with a copy-proof hook, a severable architecture, and demand validated before capital is committed holds the best risk-adjusted position this genre offers. Execute Phase 0 now; let the gates decide the rest.
<!-- src: dim01 ^3 ^35 ^43 ; insight 6 -->

# References

*Citations in chapters use [^N^] markers disambiguated by dimension-brief group; indices are preserved from the underlying research briefs.*

## Sources cited from market research (dim01)

[1] SteamDB. Slay the Spire 2 charts. https://steamdb.info/app/2868840/charts/
[2] Polygon. "Slay the Spire 2 early access broke records on Steam" (Mar 6, 2026). https://www.polygon.com/slay-spire-2-steam-concurrents-record/
[3] Icon Era. "Roguelike Sales Statistics 2026" (compiling Alinea Analytics, Sensor Tower, publisher announcements; Sep 29, 2026). https://icon-era.com/statistics/roguelike-sales/
[4] Wccftech. "Slay the Spire 2 best-selling game on Steam March 2026" (Apr 6, 2026). https://wccftech.com/slay-the-spire-2-reportedly-best-selling-game-on-steam-march-2026-beat-crimson-desert/
[5] Alinea Analytics Substack. "Slay the Spire 2: One of the best indie Steam launches of all time." https://alineaanalytics.substack.com/p/slay-the-spire-2-one-of-the-best
[6] Raijin.gg. Slay the Spire stats. https://raijin.gg/app/646570/Slay_the_Spire
[7] GamesMarket.global. Monster Train 2 market page (May 2025). https://www.gamesmarket.global/roguelike-deck-builder-monster-train-2-486b22ba00f44b6378337dc2c10e610a/
[8] GameRevenueData. Monster Train estimates. https://gamerevenuedata.com/games/monster-train/
[9] Gamalytic. Monster Train 2 stats. https://gamalytic.com/game/2742830
[10] Wikipedia. Balatro. https://en.wikipedia.org/wiki/Balatro
[11] Innovecs. "Mobile Game Monetization in 2026" (AppMagic data). https://www.innovecsgames.com/blog/mobile-game-monetization/
[12] WNHub. PlayStack H1 2025 financials (Sep 19, 2025). https://wnhub.io/news/stores-and-publishing/item-48861
[13] Video Game Insights (Sensor Tower). Wildfrost. https://app.sensortower.com/vgi/game/wildfrost
[14] SteamDB. Wildfrost charts. https://steamdb.info/app/1811990/charts/
[15] GamePur. "Inscryption has sold over 1 million copies" (Jan 5, 2022). https://www.gamepur.com/news/inscryption-has-sold-over-1-million-copies
[16] LEVVVEL. Inscryption statistics (VG Insights/Game World Observer data). https://levvvel.com/inscryption-statistics/
[17] Gamalytic. Inscryption stats. https://gamalytic.com/game/1092790
[18] Gamalytic. Griftlands stats. https://gamalytic.com/game/601840
[19] games-stats.com. Top Roguelike Deckbuilder games (2025 snapshot). https://games-stats.com/steam/?tag=roguelike-deckbuilder
[20] steam-revenue-calculator.com. Cobalt Core. https://steam-revenue-calculator.com/app/2179850/cobalt-core
[21] Raijin.gg. Astrea: Six-Sided Oracles. https://raijin.gg/app/1755830/Astrea_SixSided_Oracles
[22] Gamalytic. Astrea stats. https://gamalytic.com/game/1755830
[23] NerdGirlThoughts. Tainted Grail: Conquest sales estimate (May 2022). https://nerdgirlthoughts.game.blog/2022/05/21/quick-look-tainted-grail-conquest-justonepercent-42-100/
[24] VGChartz. "Tainted Grail: The Fall of Avalon Sales Top 1 Million Units" (Jan 20, 2026). https://www.vgchartz.com/article/466801/tainted-grail-the-fall-of-avalon-sales-top-1-million-units/
[25] Video Game Insights (Sensor Tower). Roguebook. https://app.sensortower.com/vgi/game/roguebook
[26] SteamDB. Chrono Ark. https://steamdb.info/app/1188930/info/
[27] PCGamesN. "Newly launched anime style RPG deckbuilder nets 90% rating on Steam" (May 6, 2024). https://www.pcgamesn.com/chrono-ark/steam-rating-players
[28] Raijin.gg. Library Of Ruina. https://raijin.gg/app/1256670/Library_Of_Ruina
[29] Gamalytic. Library Of Ruina stats. https://gamalytic.com/game/1256670
[30] IsThereAnyDeal. Touhou: Lost Branch of Legend history. https://isthereanydeal.com/game/touhou-lost-branch-of-legend/history/
[31] KoreaPortal. "Anime Gacha Games Dominate Steam in 2025" (Jul 21, 2025). https://en.koreaportal.com/articles/53674/20250721/anime-gacha-games-dominate-steam-2025-uma-musume-blue-archive.htm
[32] Sportskeeda. Top 10 anime mobile games of 2025 by revenue (Jan 3, 2026). https://www.sportskeeda.com/esports/top-10-anime-mobile-games-2025-revenue
[33] Strategic Revenue Insights. Anime Mobile Games Market. https://www.strategicrevenueinsights.com/industry/anime-mobile-games-market
[34] Mordor Intelligence. Anime Market. https://www.mordorintelligence.com/industry-reports/anime-market
[35] SteamDB. Roguelike Deckbuilder tag release stats. https://steamdb.info/stats/releases/?tagid=1091588
[36] Steam Page Analyzer. Roguelike Deckbuilder Niche Report (Sep 27, 2026). https://www.steampageanalyzer.com/niches/roguelike-deckbuilder
[37] Febspot. summary of Chris Zukowski / How To Market A Game "What the hell happened in 2025" (Jan 28, 2026). https://www.febspot.com/explore/2025-steam-releases-608-reached-1000-reviews/
[38] VoxBooster. "Indie Game Statistics (2026)". https://voxbooster.com/blog/indie-game-statistics-2026/
[39] GameDiscoverCo. "Why did this excellent roguelike deckbuilder fail to scale?" (Apr 8, 2025). https://newsletter.gamediscover.co/p/why-did-this-excellent-roguelike
[40] Spawnpoint Marketing. "We Have Hit 'Peak Roguelite'" (Jul 23, 2026). https://spawnpointmarketing.substack.com/p/roguelite-fatigue-is-brewing-on-the
[41] SpicyGaming.net. "How Adult Games Became a $250 Million Sector in 2025" (Dec 29, 2025). https://www.spicygaming.net/adult-industry-news/steams-secret-goldmine-how-adult-games-became-a-250-million-sector-in-2025/
[42] DoujinBuyer. "Is DLsite Safe and Legit?" (viviON/GEO financial data; Sep 30, 2026). https://doujinbuyer.com/is-dlsite-safe/
[43] Raijin.gg. Karryn's Prison sales & revenue. https://raijin.gg/app/1619750/Karryns_Prison/sales-revenue
[44] DoujinBuyer. Karryn's Prison Steam vs DLsite (Sep 15, 2026). https://doujinbuyer.com/karryns-prison-steam-vs-dlsite/
[45] Gamalytic. HuniePop stats. https://gamalytic.com/game/339800
[46] Medium (K. Thongchan). "Analysis of Hentai Games and Market Trends" (Feb–Apr 2025). https://klaothongchan.medium.com/analysis-of-hentai-games-and-market-trends-c93b31885214
[47] Sensor Tower. Action & Strategy deep dive 2026 (mirrored). https://www.fxbaogao.com/detail/5432118
[51] Mordor Intelligence. Indie Game Market (Jan 29, 2026). https://www.mordorintelligence.com/industry-reports/indie-game-market

## Sources cited from PC distribution platforms & adult-content policy (dim02)

[1] Dexerto. "Steam quietly begins removing adult games over new rule," 2025-07-17. https://www.dexerto.com/gaming/steam-quietly-begins-removing-adult-games-over-new-rule-3227358/
[2] ResetEra/Automaton. "Steam rules updated to prohibit content that violates rules set forth by payment processors," 2025-07-16. https://www.resetera.com/threads/1244670/
[3] Delisted Games. "Steam's updated content guidelines crack down on 'adult only content', over 150 games & DLC delisted," 2025-07-17. https://delistedgames.com/steams-updated-content-guidelines-crack-down-on-adult-only-content-over-150-games-dlc-delisted/
[4] AUTOMATON WEST. "Games on Steam can no longer be updated with NSFW content post-launch," 2025-09-19. https://automaton-media.com/en/news/games-on-steam-can-no-longer-be-updated-with-nsfw-content-post-launch-but-valve-isnt-the-problem-developer-says/
[5] The Kon Network. "Steam Payment Processor Censorship And Adult Content Rules," 2025-07-17 (upd. 2026-07-31). https://thekonnetwork.com/steam-payment-processor-censorship/
[6] Steamworks Documentation. "Content Survey". https://partner.steamgames.com/doc/gettingstarted/contentsurvey
[7] Promise Legal. "Steam, Epic & Itch.io: What Your Distribution Contract Actually Says," 2026-06-03. https://blog.promise.legal/indie-game-studio-distribution-contracts-steam-epic/
[8] Immutable. "Steam's Cut: 30% of Sales," 2026-07-07. https://www.immutable.com/guides/how-much-does-steam-take
[9] Video Games Chronicle. "Valve has 'significantly' rewritten Steam's rules for AI disclosure," 2026-01-17. https://www.videogameschronicle.com/news/valve-has-significantly-rewritten-steams-rules-for-how-developers-much-disclose-ai-use/
[10] Legal Moves Law Firm. "Steam AI Policy: What Every Game Developer Needs to Know," 2026-03-05. https://legalmoveslawfirm.com/steam-ai-policy/
[11] The Spot Mediafilm. "Steam's New Adult Game Ban Apparently Not Implemented in Germany," 2025-07-18. https://the-spot-mediafilm.com/pascal-wagner/payment-processor-demands-steams-new-adult-game-ban-apparently-not-implemented-in-germany-3c271f59f1d455363b1f8c7bd2184605
[12] Steam Community. "Adult games geolocked in Germany and China," 2024–2026. https://steamcommunity.com/discussions/forum/0/4423185135321563852/
[13] ResetEra/SteamDB. "Steam will no longer display games with no Age Rating in Germany starting 15th November 2024". https://www.resetera.com/threads/998304/
[14] Tech-Insider. "Steam Australia Age Verification: R18+ Credit Card Rule," 2026-09-27. https://tech-insider.org/steam-australia-age-verification-r18-credit-card-2026/
[15] PCMag. "Itch.io Begins Reindexing Adult Games, With One Major Catch," 2025-08-04. https://me.pcmag.com/en/games/31511/itchio-begins-reindexing-adult-games-with-one-major-catch
[16] Kotaku. "Itch.io Is Returning Free NSFW Games To Its Store," 2025-08-01. https://kotaku.com/itch-nsfw-adult-games-visa-mastercard-collective-shout-2000614199
[17] itch.io. "Update on NSFW content," 2025-07-24. https://itch.io/updates/update-on-nsfw-content
[18] itch.io forum. "Indexing new paid NSFW games (this shouldn't happen)," 2026-06-16. https://itch.io/t/6491854/indexing-new-paid-nsfw-games-this-shouldnt-happen
[19] Reddit r/itchio. "Why has itch.io not reindexed paid NSFW games yet?" https://www.reddit.com/r/itchio/comments/1tcrtha/
[20] Generalist Programmer. "How to Make Money on Itch.io (2026)," 2026-03-06. https://generalistprogrammer.com/tutorials/how-to-make-money-on-itchio-indie-game-guide
[21] itch.io Docs. "Accepting Payments and Getting Paid". https://itch.io/docs/creators/payments
[22] GosuGamers. "GOG's FreedomToBuy campaign sees over a million claim free NSFW games," 2025-08-05. https://www.gosugamers.net/entertainment/news/76554-gog-s-freedomtobuy-campaign-sees-over-a-million-claim-free-nsfw-games-in-censorship-protest
[23] This Week in Videogames. "'Horses' Refused Distribution on Epic Games Store Hours Before Release," 2025-12-02. https://thisweekinvideogames.com/news/horses-banned-from-epic-games-store-hours-before-release/
[24] Tech-Insider. "itch.io vs GOG vs Epic Games Store 2026," 2026-06-19. https://tech-insider.org/itchio-vs-gog-vs-epic-games-store-2026/
[25] Epic Games Store Content Guidelines. https://dev.epicgames.com/docs/epic-games-store/requirements-guidelines/content-ratings/content-guidelines
[26] Game Developer. "Horses banned from Epic Games Store just 24 hours before launch," 2025-12-03. https://www.gamedeveloper.com/business/horses-banned-from-epic-games-store-just-24-hours-before-launch
[27] Game Informer. "Steam And The Epic Games Store Refuse To Sell Indie Horror Game Horses," 2025-12-02. https://gameinformer.com/2025/12/03/...
[28] Wikipedia. "JAST USA". https://en.wikipedia.org/wiki/JAST_USA
[29] MobyGames. "Denpasoft". https://www.mobygames.com/company/38548/denpasoft/
[30] FAKKU Games on itch.io. https://fakku.itch.io/
[31] vnpaths. "Steam vs JAST vs MangaGamer," 2026-08-27. https://vnpaths.com/steam-vs-jast-vs-mangagamer/
[32] games-stats.com, Kagura Games publisher analytics. https://games-stats.com/steam/?publisher=kagura-games
[33] HENTAI Game Media. "All About DLsite," 2025-08-04. https://jpgamemedia.com/all-about-dlsite-japans-largest-doujin-download-store/
[34] DLsite. "Creator Registration (overseas)". https://www.dlsite.com/modpub/lp/overseas/creator/index_en_us.html
[35] DoujinBuyer. "DLsite Sales 2026," 2026-09-30. https://doujinbuyer.com/dlsite-sale-guide/
[36] Lemma Soft Forums. "where to sell your VNs?" (2011, fee data dated). https://lemmasoft.renai.us/forums/viewtopic.php?t=12380
[37] Raijin.gg. "Ark Re:Code player statistics (Publisher: Nutaku Publishing)," 2026-02-04. https://raijin.gg/app/3587140/Ark_ReCode/player-count
[38] GamesIndustry.biz. "Valve refutes Mastercard's denial it has not pressured game platforms over NSFW content," 2025-08-04. https://www.gamesindustry.biz/valve-refutes-mastercards-denial-it-has-not-pressured-game-platforms-over-nsfw-content
[39] AUTOMATON WEST. "Credit card companies' censorship of video games… Japanese politician says," 2025-09-11. https://automaton-media.com/en/news/credit-card-companies-censorship-of-video-games-is-thriving-on-peoples-lack-of-awareness-japanese-politician-says/
[40] Stripe. "Prohibited and Restricted Businesses". https://stripe.com/legal/restricted-businesses
[41] PayPal. "Acceptable Use Policy". https://www.paypal.com/us/legalhub/paypal/acceptableuse-full
[42] Scrile. "Adult Payment Processing 2025," 2025-11-06. https://www.scrile.com/blog/adult-payment-processing-2025
[43] Pandablue. "Monetization Models in the Adult Content Industry," 2024–2025. https://www.pandablue.com/blog/monetization-models-in-the-adult-content-industry-2024-2025
[44] Wikipedia. "Financial censorship". https://en.wikipedia.org/wiki/Financial_censorship
[45] Nook Gaming. "How to Find and Install 18+ Visual Novel Patches on Steam," 2026-10-04. https://www.nookgaming.com/how-to-find-and-install-18-visual-novel-patches-on-steam-beginners-guide/
[46] ResetEra. "Steam not allowing official discussions of adult patches for 18+ games" (MangaGamer statement), 2017. https://www.resetera.com/threads/steam-not-allowing-official-discussions-of-adult-patches-for-18-games.5214/
[47] Polygon. "Adult visual novels to be censored further or removed from Steam," 2018-05-18. https://www.polygon.com/2018/5/18/17368814/steam-visual-novels-nsfw-takedown-valve/
[48] TechInBengali. "Steam's New NSFW Policy: Valve Blocks Adult Content Updates," 2025-09-17. https://en.techinbengali.com/steam-nsfw-policy-valve-blocks-adult-updates/
[50] ixbt.games. "Steam Bans Adding Adult Content with Patches," 2025-09-19. https://ixbt.games/en/news/2025/09/19/...

## Sources cited from mobile & console distribution and age ratings (dim03)

[1] support.google.com. https://support.google.com/googleplay/android-developer/answer/9878810?hl=en
[2] developer.apple.com. https://developer.apple.com/app-store/review/guidelines/ ; https://www.apple.com/legal/app-store/transparency/2025/
[3] scribehow.com. https://scribehow.com/o/lraXhcTeQmOT1f8ec4GFHQ/page/Spicychat_AI_Review_2026_Latest_Updates_and_Alternatives__-Q0m15gTTdu8lu4LSSlK0w
[4] tribune.com.pk. https://tribune.com.pk/story/2577583/anime-game-hides-characters-after-apple-flags-artwork-as-potentially-offensive
[5] gameinformer.com. https://gameinformer.com/2026/04/10/google-play-store-removes-doki-doki-literature-club-four-months-after-launch ; https://www.gamesindustry.biz/google-removes-doki-doki-literature-club-from-play-store
[6] capgo.app. https://capgo.app/blog/app-store-age-ratings-guide/ ; https://esrb-wp.azurewebsites.net/blog/esrb-ratings-expand-to-mobile-via-new-global-rating-system/
[7] shattered.io. https://shattered.io/loot-box-odds-disclosure-laws-2026/ ; https://www.ohsgaming.com/knowledge-base/social-casino-monetization-guide
[8] boards.4chan.org. https://boards.4chan.org/vmg/thread/1883443/horizon-walker
[9] pcgamer.com. https://www.pcgamer.com/gaming-industry/itch-io-latest-in-platforms-pressured-by-credit-card-companies-as-well-as-activist-group-collective-shout-which-has-successfully-caught-an-award-winning-indie-and-more-in-the-crossfire/ ; https://www.gamedeveloper.com/business/the-igda-calls-wave-of-adult-game-delistings-a-form-of-creative-suppression- ; https://www.gamesmarket.global/adult-games-ftc-chairman-ferguson-writes-warning-letter-to-payment-providers/
[10] automaton-media.com. https://automaton-media.com/en/news/dlsite-launches-experimental-service-for-playing-sfw-and-adult-doujin-pc-games-on-mobile-devices/ ; https://automaton-media.com/en/news/japanese-content-platform-dlsite-gets-its-own-official-credit-card-amidst-visa-and-mastercard-suspensions/ ; https://doujinbuyer.com/dlsite-payment-guide/
[11] resetera.com. https://www.resetera.com/threads/google-has-removed-doki-doki-literature-club-from-the-google-play-store-due-to-its-depiction-of-sensitive-themes.1487383/ ; https://apple.gadgethacks.com/news/ai-porn-startup-sues-apple-over-app-store-rules-enforcement-gap/
[12] businessinsider.com. https://www.businessinsider.com/sony-metoo-censorship-playstation-games-2019-4 ; https://automaton-media.com/en/news/upcoming-bishoujo-game-gets-particularly-heavy-censorship-in-japanese-playstation-release/
[13] ricedigital.co.uk. https://ricedigital.co.uk/adult-content-on-switch-is-risky/
[14] generalistprogrammer.com. https://generalistprogrammer.com/tutorials/nintendo-switch-game-development-complete-guide ; https://gamedo.live/news/how-to-port-indie-game-consoles-2026 ; https://zebonastic.substack.com/p/how-game-patches-are-created
[15] en.wikipedia.org. https://en.wikipedia.org/wiki/Entertainment_Software_Rating_Board ; https://blog.oceanmedia.hr/post/how-to-get-an-esrb-rating-2026-console-guide ; https://automaton-media.com/en/news/getting-a-japanese-cero-age-rating-for-your-game-is-not-only-expensive-but-costs-extra-per-platform-giving-small-creators-a-very-hard-time/ ; https://www.juegostudio.com/blog/video-games-banned-in-australia
[16] particlebit.wordpress.com. https://particlebit.wordpress.com/2016/04/13/esrb-ratings-ao-games/ ; https://www.esrb.org/faqs/
[17] en.wikipedia.org. https://en.wikipedia.org/wiki/Australian_Classification_Board ; https://www.refused-classification.com/ ; https://famiboards.com/threads/silent-hill-f-banned-in-australia-due-to-being-refused-classification-by-acb-through-iarc.12963/
[18] capgo.app. https://capgo.app/blog/app-store-age-ratings-guide/ ; http://www.melonfarmers.co.uk/thread00450_western_censorship_of_japanese_games.htm
[19] pocketgamer.biz. https://www.pocketgamer.biz/balatro-nears-44m-on-mobile-amid-a-sudden-spending-surge/ ; https://www.pocketgamer.biz/unreal-engines-royalty-fee-reduction-balatro-makes-it-on-mobile-and-zenless-zone-zeros-revenue-week-in-views/ ; https://gamedev.net/news/premium-mobile-games-are-back-with-releases-up-77-in-2025-r4367/
[20] gamedev.net. https://gamedev.net/news/premium-mobile-games-are-back-with-releases-up-77-in-2025-r4367/ ; https://cdkeyprices.com/news/balatro-drives-77-surge-in-premium-mobile-game-releases
[21] dudelemon.com. https://dudelemon.com/blog/app-store-vs-google-play-fees ; https://tms-outsource.com/blog/posts/google-play-store-fees/
[22] prnewswire.com. https://www.prnewswire.com/news-releases/sensor-tower-state-of-gaming-gaming-drove-94-billion-in-revenue-in-2025-downloads-reached-52-billion-302696303.html ; https://investgame.net/news/pdf/global-games-market-report-2025/

## Sources cited from game engine / tech stack (dim04)

[1] Wikipedia. "Slay the Spire". (accessed Oct 2026). https://en.wikipedia.org/wiki/Slay_the_Spire
[2] Wikipedia. "Slay the Spire II". (accessed Oct 2026). https://en.wikipedia.org/wiki/Slay_the_Spire_II
[3] Wikipedia. "Monster Train". (accessed Oct 2026). https://en.wikipedia.org/wiki/Monster_Train
[4] MobyGames, Monster Train releases. https://www.mobygames.com/game/145833/monster-train/releases/
[5] ScreenRant. "Shiny Shoe's CEO Talks Monster Train, Inkbound" (2024-06-25). https://screenrant.com/inkbound-monster-train-mark-cooke-interview/
[6] Film Stories. "Monster Train preview" (2020-04-20). https://filmstories.co.uk/gaming/monster-train-literally-a-train-full-of-monsters/
[7] Wikipedia. "Löve (game framework)". ) (accessed Oct 2026). https://en.wikipedia.org/wiki/L%C3%B6ve_(game_framework
[8] GameFromScratch. "Balatro Made with Love... Love2D That is" (2024-03-25). https://gamefromscratch.com/balatro-made-with-love-love2d-that-is/
[9] StratGG. "Slay the Spire 2 Early Access" (2026-03-29). https://www.stratgg.com/guides/early-access/
[10] PanoramaPlays. "Mega Crit" (2026-04-09). https://panoramaplays.com/mega-crit/
[11] Ziva.sh. "8 Best 2D Game Engines in 2026" (2026-10-07). https://ziva.sh/blogs/best-2d-game-engines
[12] GameGen. "Unity vs. Unreal Engine vs. Godot... in 2026" (2026-07-09). https://www.gamegen.com/unity-vs-unreal-engine-vs-godot-which-game-engine-should-you-learn-first-in-2026
[13] InvestGame. "Tencent has led an $18m Series B into W4 Games" (2026-08-30). https://investgame.net/news/tencent-has-led-an-18m-series-b-into-w4-games-founded-by-the-creators-of-the-open-source-godot-engine/
[14] Tech-Insider. "Godot vs Unity: 1 Clear Winner in [2026]" (2026-04-05). https://tech-insider.org/godot-vs-unity-2026/
[15] RocketBrush. "Godot vs Unity Comparison 2026" (2026-07-03). https://rocketbrush.com/blog/godot-vs-unity
[16] GeneralistProgrammer. "Defold 2D Game Tutorial: Complete Cross-Platform Guide 2025" (2025-10-03). https://generalistprogrammer.com/tutorials/defold-2d-game-complete-cross-platform-tutorial
[17] Grokipedia. "Defold" (2025-11-03). https://grokipedia.com/page/Defold
[18] Defold official. "Always free and Developer-Friendly". https://www.defold.com/open/
[19] egmatic. "Top Unity Alternatives... 2026" (2026-05-22). https://egmatic.com/blog/top-unity-alternatives-budget-friendly-game-engines-2026
[20] Cubix. "Best 2D Game Engines in 2026: Complete Comparison" (2026-07-14). https://www.cubix.co/blog/best-2d-game-engines-complete-comparison-guide/
[21] GeneralistProgrammer. "Unreal Engine Game Development: Complete Guide to UE5 in 2025" (2025-10-03). https://generalistprogrammer.com/unreal-engine
[22] MonoGame official overview (builder.io mirror). https://best-of-web.builder.io/library/MonoGame/MonoGame
[23] egmatic. "GameMaker Alternatives 2026" (2026-09-12). https://egmatic.com/blog/gamemaker-alternatives-8-better-options-2026
[24] labhub. "Open Source Game Engines 2026 Deep Dive" (2026-05-16). https://labhub.hopto.org/blog/culture/2026-05-16-open-source-game-engines-2026-godot-4-4-defold-bevy-gamemaker-phaser-construct-stride-pixijs-deep-dive?lang=en
[25] Ziva.sh. "Godot Mobile in 2026: Ready for Premium, Not Live Service" (2026-04-09). https://ziva.sh/blogs/godot-mobile
[26] Godot Engine blog. "Current state of C# platform support in Godot 4.2" (2024-01-26). https://godotengine.org/article/platform-state-in-csharp-for-godot-4-2/
[27] Godot Docs. "Exporting for iOS". https://docs.godotengine.org/cs/4.x/tutorials/export/exporting_for_ios.html
[28] Godot Forum. "Is the iOS support 'good enough' when using the mono version for a full release?" (2025-12-01). https://forum.godotengine.org/t/is-the-ios-support-good-enough-when-using-the-mono-version-for-a-full-release/128950
[29] Thunkable Community. "Google Play requires all apps to meet target API level 35" (2025-07-06). https://community.thunkable.com/t/google-play-requires-all-apps-to-meet-target-api-level-35/3974610
[30] IT Path Solutions. "Android 15 API 35 Compliance" (2025-10-10). https://www.itpathsolutions.com/android-api-35-compliance-services
[31] Nineva Studios. "Game Porting to Mobile: A Technical Checklist" (2026-04-18). https://ninevastudios.com/blog/mobile-game-porting-checklist
[32] Pingle Studio. "How to Provide Game Porting to iOS in One Quarter" (2024-03-12). https://pinglestudio.com/blog/porting/how-to-provide-game-porting-to-ios-in-one-quarter
[33] damien.zone. "Modding Balatro on PC to add touch controls" (2025-03-02). https://damien.zone/modding-balatro-on-pc-to-add-touch-controls/
[34] Steam Community. "Linux Version :: Balatro" (citing love2d.org/wiki/Game_Distribution) (2024-06-18). https://steamcommunity.com/app/2379780/discussions/0/6234751708921776173/
[35] SteamDeckHQ. "How to Mod Balatro On The Steam Deck" (2025-01-03). https://steamdeckhq.com/tips-and-guides/how-to-mod-balatro-on-steam-deck/
[36] Slashskill. "How to Build a Card Game in Godot 4: Deckbuilder Systems from Scratch" (2026-03-18). https://www.slashskill.com/how-to-build-a-card-game-in-godot-4-deckbuilder-systems-from-scratch/
[37] GeneralistProgrammer. "Godot 4 Card Game Tutorial" (2026-06-17). https://generalistprogrammer.com/tutorials/godot-4-card-game-tutorial-build-deck-based-game
[38] GitHub, sundowns/deckbuilder-template (2024-06-15). https://github.com/sundowns/deckbuilder-template
[39] GitHub, StephenMRicks85/turn-based-deckbuilder-godot (2025-12-14). https://github.com/StephenMRicks85/turn-based-deckbuilder-godot
[40] Reddit r/slaythespire. "I'm open sourcing my roguelike deckbuilder framework". https://www.reddit.com/r/slaythespire/comments/1phk8v8/im_open_sourcing_my_roguelike_deckbuilder/
[41] Calculator City. "Balatro Seed Calculator" (2026-01-24). https://cal2.calculator.city/balatro-seed-calculator/
[42] StackOverflow. "Pseudo random number generator with > 64 bit seed for a 52 card deck shuffle" (2012). https://stackoverflow.com/questions/9863377/
[43] Godot Asset Library. "Godot Mod Loader 6.3.0" (2025-01-30). https://godotengine.org/asset-library/asset/1938
[44] GitHub, GodotModding org & Godot-Steam-Workshop-Uploader. https://github.com/GodotModding ; https://github.com/GodotModding/Godot-Steam-Workshop-Uploader
[45] Godot Mod Loader wiki. https://wiki.godotmodding.com/
[46] Game Theory (gamegarden.online), DCC tool map 2025–26. https://gamegarden.online/game-theory/11-dev/art/
[47] kudos.tv. "Live2D Cubism: Pricing, Free vs Pro" (2023-08-11). https://kudos.tv/blogs/stream-blog/live2d
[48] Live2D official. "Compare Features – Cubism FREE vs PRO". https://www.live2d.com/en/cubism/comparison/
[49] More About Games. "24 Best Game Art Creation Software" (2025-08-25). https://moreaboutgames.com/best-game-art-creation-software-for-indie-developers/
[50] SaaSHub. "DragonBones Alternatives" (2025-08-26). https://www.saashub.com/dragonbones-alternatives
[51] Godot Shaders. "2D Cell/Toon Style Shader" (2024-07-07). https://godotshaders.com/shader/2d-cell-toon-style-shader/
[52] Baldur Games. "Stylized Toon/Cel Shaders in Godot" (2024-03/05). https://baldurgames.com/posts/stylized-shaders-godot
[53] Roystan. "Unity Toon Shader Tutorial". https://roystan.net/articles/toon-shader/
[54] Godot Docs. "Internationalization" (4.6). (i18n section listing) /. https://docs.godotengine.org/en/4.6/tutorials/performance/vertex_animation/ ; https://docs.godotengine.org/en/latest/tutorials/i18n/localization_using_gettext.html
[55] hoodie-cat.dev. "The hidden feature of pluralization in CSV in Godot" (2026-05-26). https://hoodie-cat.dev/godot-pluralization/
[56] GeneralistProgrammer. "Game Localization: Complete Guide" (2025-10-03). https://generalistprogrammer.com/game-localization
[57] Trellis2. "Godot MCP: Complete Setup Guide & Server Comparison (2025)" (accessed 2026-09). https://trellis2.app/blog/godot-mcp
[58] Glama, Godot MCP related servers (2026-08-17). https://glama.ai/mcp/servers/vberai/godot-mcp/related-servers
[59] Ziva.sh. "Godot MCP Setup: Connect Claude Code or Codex" (2026-09-19). https://ziva.sh/blogs/use-claude-or-chatgpt-with-godot
[60] GitHub, IvanMurzak/Unity-MCP. (see also pickmcp.com listing, 2026-08-07: 3,859 stars, Apache-2.0). https://github.com/ivanmurzak/unity-mcp
[61] unifuncs. "What Is MCP Tool for Unity and Godot?" (2026-09-11). https://unifuncs.com/s/gapelphD
[62] dev.to. "I Built a Deckbuilder Game Engine with Kiro" (2025-12-01). https://dev.to/michaelinzo/i-built-a-deckbuilder-game-engine-with-kiro-from-specs-to-slay-the-spire-3e4l
[63] Summer Engine. "How to Make a Deckbuilder Like Slay the Spire (With AI)" (2026-06-06). https://www.summerengine.com/blog/make-a-deckbuilder-like-slay-the-spire
[64] Rosebud AI lab. "How to Make a Game Like Slay the Spire" (2026-05-18). https://lab.rosebud.ai/blog/how-to-make-a-slay-the-spire-game
[65] The Verge. "Unity has eliminated its controversial runtime fee" (2024-09-12). https://www.theverge.com/2024/9/12/24242937/unity-runtime-fee-cancelled-subscription-pricing
[66] Unity official blog. "Unity is Canceling the Runtime Fee" (2024-09-12). https://unity.com/blog/unity-is-canceling-the-runtime-fee
[67] AppVerra. "Unity Pricing Changes Explained... 2025". https://appverra.co/unity-pricing-changes-explained-what-developers-need-to-know-in-2025
[68] dcfmodeling. "Unity Software Inc. PESTLE Analysis [Nov-2025]". https://dcfmodeling.com/products/u-pestel-analysis
[69] Reddit r/unity. "Unity 2025, using older terms" (2025-07-17). https://www.reddit.com/r/unity/comments/1ffefpz/unity_2025_using_older_terms/
[70] Reddit r/gamedev. "Unity Pricing Changes & Runtime Fee Cancellation". https://www.reddit.com/r/gamedev/comments/1oto28q/unity_pricing_changes_runtime_fee_cancellation/
[71] udit.es. "Unity vs Unreal in 2025" (2025-10-20). https://www.udit.es/en/unity-vs-unreal-en-2025-licencias-curva-de-aprendizaje-y-salidas-profesionales/
[72] W4 Games, W4 Consoles pricing. https://www.w4games.com/w4consoles
[73] 4Gamer.net. "W4 Consoles正式リリース" (2024-10-09). https://www.4gamer.net/games/817/G081785/20241009015/
[74] indiegamesjp. "GodotエンジンがNintendo Switch 2に対応" (2025-10-20). https://indiegamesjp.dev/?p=10919
[75] GamingOnLinux. "Godot 4.3 dev 1... W4 Games on console support" (2023-12-22). https://www.gamingonlinux.com/2023/12/godot-43-dev-1-brings-major-rendering-changes-plus-w4-games-on-console-suppor/

## Sources cited from AI-augmented programming workflows (dim05)

[1] Becker et al. (METR), Measuring the Impact of Early-2025 AI on Experienced OSS Developer Productivity. https://arxiv.org/pdf/2507.09089
[2] METR 2026 follow-up coverage. https://bigideasdb.com/vibe-coding-statistics-2026 ; https://arxiv.org/html/2606.20882v1
[3] The Productivity-Reliability Paradox (arXiv 2605.01160). https://arxiv.org/html/2605.01160v1
[4] Uvik Software, AI-Augmented Software Engineering. https://uvik.net/services/ai-augmented-software-development/
[5] Stack Overflow 2025 survey analyses. https://interclypse.com/happenings/the-ai-trust-gap-what-developers-actually-believe-about-ai-code ; https://www.saaswhizz.com/ai-coding-tools-for-developers-10-best-picks-and-hidden-risks/
[6] Morph, AI Coding Agent 2026 rankings. https://www.morphllm.com/ai-coding-agent
[7] PromptQuorum, Cursor vs Windsurf vs Copilot vs Cline. https://www.promptquorum.com/power-local-llm/cursor-vs-windsurf-vs-copilot-cline
[8] Claude Code pricing 2026. https://getcreatr.com/claude-code-pricing-2026 ; https://blog.reviewaitool.com/2026/09/07/claude-code-pricing-2026/
[9] Tooliverse, Aider Review 2026. https://tooliverse.ai/tools/aider
[10] Veracode 2026 GenAI Code Security Report (via SaasWhizz). https://www.saaswhizz.com/ai-coding-tools-for-developers-10-best-picks-and-hidden-risks/
[11] Sonar 2026 State of Code Developer Survey. https://www.sonarsource.com/blog/state-of-code-developer-survey-report-the-current-reality-of-ai-coding/ ; https://thenewstack.io/agentic-ai-verification-impact/
[12] CodeRabbit AI defect analysis (via tech-insider.org). https://tech-insider.org/ie/ai-code-quality-crisis-2026/
[13] AI-generated code share 2026 (JetBrains survey summary; Anthropic telemetry). https://fluryjanis.github.io/frog1230.github.io/blog/What-Percentage-of-Software-Is-AI-Generated-in-2026.html ; https://github.com/godfaddaai/multiplayer-ai/blob/main/docs/MARKET-THESIS.md
[14] IvanMurzak/Unity-MCP. ; CoderGamester/mcp-unity. https://github.com/ivanmurzak/unity-mcp ; https://dev.co/ai/mcp/mcp-unity
[15] happymanic.com Game Dev MCP Guide (official Unity MCP). https://happymanic.com/gamedev/mcp/
[16] Ziva.sh, Best AI Tools for Godot 2026 / AI copilot inside Godot. https://ziva.sh/blogs/best-ai-tools-for-godot-game-engine ; https://ziva.sh/blogs/ai-copilot-inside-godot-editor
[17] MindStudio, Claude + Blender MCP real-world performance. https://www.mindstudio.ai/blog/claude-blender-mcp-real-world-performance
[18] clskillshub, Claude + Blender workflow. https://clskillshub.com/blog/claude-blender-3d-modeling-workflow
[19] GameDevBench. https://arxiv.org/html/2602.11103v1 ; https://waynchi.github.io/gamedevbench/ ; https://benchlm.ai/benchmarks/gamedevbench
[20] awesome-game-gen (GameCraft-Bench, GBQA). https://github.com/Scriptwonder/awesome-game-gen
[21] Ziva.sh, Best AI Coding Assistant for Godot. https://ziva.sh/blogs/best-ai-coding-assistant-for-godot
[22] viblo.asia, 11 Godot AI plugins 2026. https://viblo.asia/p/so-sanh-11-plugin-ai-cho-godot-nam-2026-bNVQGormJvR
[23] Anthropic, Claude Code Best Practices. https://www.anthropic.com/engineering/claude-code-best-practices ; https://www.slideshare.net/slideshow/claude-code-best-practices-_-anthropic-pdf/283584350
[24] AGENTS.md best practices. https://agenhood.dev/blog/agents-md-best-practices ; https://kingy.ai/blog/the-definitive-guide-to-agents-md-what-it-is-how-to-use-it-and-why-it-matters/
[25] Spec-driven development. https://vibecoding.app/blog/spec-kit-review ; https://vibecoding.app/blog/kiro-review ; https://www.braiviq.com/playbook/spec-driven-development-2026-write-the-spec-not-the-prompt-ai-coding-agents-playbook ; https://www.shiplight.ai/blog/what-is-spec-driven-development
[26] Donchitos/Claude-Code-Game-Studios. https://github.com/Donchitos/Claude-Code-Game-Studios
[27] Althera Games, AI Game Development 2026 (UE5 case). https://altheragames.com/en/blog/ai-game-development-2026
[28] GUT / gd-tools / Godot testing. https://github.com/mansyar/gd-tools ; https://agentrulegen.com/templates/godot-gdscript
[29] GitClear code-quality analysis. https://tsukumo.ch/blog/does-ai-hurt-code-quality
[30] Doe v. GitHub status 2026. https://patentailab.com/doe-v-github-lawsuit-explained-ai-copyright-rules/
[31] AI game content copyright. https://gamegrowthadvisor.com/blog/2026-10-06-ai-generated-game-content-copyright-disclosure-risk-2026/ ; https://blog.promise.legal/ai-game-assets-copyright-steam-disclosure-2026/
[32] Steam AI disclosure 2026. https://www.strayspark.studio/blog/steam-ai-disclosure-rules-2026-indie-developer-guide ; https://legalmoveslawfirm.com/steam-ai-policy/
[33] AI de-skilling. https://explainx.ai/blog/ai-driven-de-skilling-developers-2026 ; https://reptile.haus/journal/ai-deskilling-trap-developers-losing-edge-2026/
[34] General Analysis, Claude Code Security Best Practices. https://generalanalysis.com/guides/anthropic-claude-code-security-best-practices
[35] futurepicker, 2026 tool comparison. https://futurepicker.com/cursor-vs-github-copilot-vs-windsurf-vs-claude-code-2026/
[36] LinkedIn devlog, AI-assisted Godot FPS. https://www.linkedin.com/posts/syed-athar-shah_gamedevelopment-godot-claudeai-activity-7483748892648501249-RSyY

## Sources cited from AI-augmented art production (dim06)

[1] GitHub. ahujasid/mcp-for-blender. https://github.com/ahujasid/mcp-for-blender
[2] Mixar. Blender MCP: Setup, Limits and the Alternative (2026-07-15). https://www.mixar.app/blender-agent/blender-mcp-guide
[3] GitHub. cyyprezz/krita-codex-mcp (2026-07-16). https://github.com/cyyprezz/krita-codex-mcp
[4] GitHub. nanayax3/krita-mcp (2026-02-26). https://github.com/nanayax3/krita-mcp
[5] Glama. Krita Canvas MCP by zfd0 (2026-02-22). https://glama.ai/mcp/servers/zfd0/krita-canvas-mcp
[6] LobeHub. Aseprite MCP Server (2026-02-25). https://lobehub.com/mcp/dizzd-aseprite_mcp
[7] Glama. GIMP MCP Servers (2026-10-04). ; MakeUseOf (2026-08-28). https://glama.ai/mcp/servers/integrations/gimp ; https://www.makeuseof.com/mcp-servers-turned-claude-into-desktop-automation-tool-these-apps-prove/
[8] Mike Chambers. adb-mcp (2025-06-06). https://www.mikechambers.com/blog/post/2025-06-06-exploring-ai-integration-with-adobe-photoshop-indesign-and-premiere-pro/
[9] GitHub. loonghao/dcc-mcp-photoshop. https://github.com/loonghao/dcc-mcp-photoshop
[10] innFactory. Adobe MCP integration (2026-08-22). https://innfactory.ai/en/services/companygpt/integrations/adobe/
[11] GitHub. hernantech/comfymcp (2026-01-03). https://github.com/hernantech/comfymcp
[12] mcp.film. ComfyUI MCP by artokun (2026-06-11). https://mcp.film/mcps/comfyui-artokun/
[13] Wireflow. ComfyUI MCP: 9 Servers and Tools Compared for 2026 (2026-08-03). https://www.wireflow.ai/blog/best-comfyui-mcp-tools-in-2026
[14] Glama. comfyui-mcp create_workflow tool (2026-09-30). https://glama.ai/mcp/servers/SwayamJoshi87/comfyui-mcp/tools/create_workflow
[15] Krita AI Diffusion official site. https://kritaaidiffusion.com/
[16] Krita AI Handbook. Regions. https://docs.interstice.cloud/regions/
[17] GitHub Discussion #1823. Acly/krita-ai-diffusion (2025-06-12). https://github.com/Acly/krita-ai-diffusion/discussions/1823
[18] kindanai.com. ControlNet 1.1 Lineart/Anime Lineart (2023-10-17). https://kindanai.com/en/controlnet-lineart-anime-lineart/
[19] Open Laboratory. ControlNet SD1.5 Line Art. https://openlaboratory.com/models/control-sd15-lineart/
[20] Stable Diffusion Art. Consistent character from different angles (2024-08-25). https://stable-diffusion-art.com/consistent-character-view-angle/
[21] RunComfy Learn. Create Consistent Characters with IPAdapter (2024-01-21). https://learn.runcomfy.com/create-consistent-characters-with-ipadapter
[22] localaimaster. Train an Image LoRA Locally (2026-06-20). https://localaimaster.com/blog/image-lora-training-local-guide
[23] qwe.edu.pl. SD LoRA Training Beginner's Guide (2026-05-21). https://www.qwe.edu.pl/tutorial/stable-diffusion-lora-training-beginners-guide/
[24] Zhang et al.. LayerDiffuse, arXiv:2402.17113 (2024-02-27). https://arxiv.org/abs/2402.17113 ; https://github.com/lllyasviel/sd-forge-layerdiffuse
[25] Liu/Song et al.. OmniPSD, arXiv:2512.09247 (2025-12-10). https://arxiv.org/html/2512.09247v1
[26] GitHub. showlab/OmniPSD. https://github.com/showlab/OmniPSD
[27] RunDiffusion. Image-to-Layers with PSD Export (2025-10-31). https://www.rundiffusion.com/introducing-image-to-layers-a-rundiffusion-exclusive-workflow-with-psd-export
[28] AICU. Paints-Undo release coverage (2024-09-05). https://corp.aicu.ai/en/paints-undo20240709 ; https://github.com/lllyasviel/Paints-UNDO
[29] Animagine XL 4.0 model card. https://prompthero.com/ai-models/animagine-xl-4-0-download
[30] note.com/kazuya_bros. Animagine vs Illustrious/NoobAI comparison (2025-05-19). https://note.com/kazuya_bros/n/n84fa6fe9360b?hl=en
[31] localaimaster. Best Local Anime Image Model: Illustrious vs NoobAI (2026-09-27). https://localaimaster.com/blog/best-local-anime-image-model
[32] offlinecreator. Pony Diffusion V6 XL Download & License (2026-09-06). https://offlinecreator.com/download/pony-diffusion-v6-xl-download
[33] checkthat.ai. Best Stable Diffusion Models 2026 (2026-07-16). https://checkthat.ai/answers/what-are-the-best-stable-diffusion-models
[34] ixiegaming. Expanding Creativity with AI: Game Art Pipelines (2025-09-10). https://www.ixiegaming.com/expanding-creativity-with-ai/
[35] IJSSRR. Impact of Generative AI on Freelance and Professional Artists. https://ijssrr.com/journal/article/download/3536/2472/
[36] Alibaba product-insights. Ethically Sourcing AI Anime Assets (2026-02-28). https://www.alibaba.com/product-insights/how-to-ethically-source-ai-generated-anime-character-assets-for-indie-games.html
[37] tech-insider.org. Steam AI Disclosure 2026 (2026-07-28). https://tech-insider.org/steam-ai-disclosure-2026/
[38] remio.ai. Steam AI Disclosure Policy Updated (2026-01-19). https://www.remio.ai/post/steam-ai-disclosure-policy-updated-efficiency-tools-now-exempt
[39] tbreak. Steam updates AI disclosure policy (2026-07-06). https://tbreak.com/steam-ai-disclosure-policy-update-developers/
[40] Llama & Griffin. Steam Next Fest June 2026 AI Disclosure Report. https://www.llamagriffin.com/Data/SteamNextFestJune2026/part-2.html
[41] Legal Moves Law Firm. Steam AI Policy (2026-03-05). https://legalmoveslawfirm.com/steam-ai-policy/
[42] sinfulshadows. AI Capsule Art on Steam (2026-06-22). https://sinfulshadows.com/news/ai-capsule-art-is-poisoning-steams-storefront-the-scale-the-stigma-and-why-valve-wont-let-you-escape-it
[43] Shumaker. Copyright Protection for AI-Created Works (2026-07-27). https://www.shumaker.com/insight/copyright-protection-for-ai-created-works-what-your-business-needs-to-know-2/
[44] fastcopyrightfiling. Copyright Registration for AI-Assisted Works (2026-09-30). https://www.fastcopyrightfiling.com/articles/copyright-registration-for-ai-assisted-works
[45] drodio. The Slide Rule Moment (2026-01-10). https://drodio.com/the-slide-rule-moment-when-better-tools-threatened-real-work/
[46] Nolan Labs. Can you use AI in a film? (2026-10-01). https://nolanlabs.io/blog/can-you-use-ai-in-a-film
[47] skill.re. AI Output Copyright / IP Strategy (2026-06-10). https://skill.re/learn/ai-governance-l2/ai-output-copyright-generated-content-ip-strategy/
[48] Nieman Lab. AI-generated art sparks furious backlash from Japan's anime community (2022-11). https://www.niemanlab.org/2022/11/ai-generated-art-sparks-furious-backlash-from-japans-anime-community/
[49] Automaton West. pixiv ToS revision on AI misuse (2023-05-11). https://automaton-media.com/en/nongaming-news/20230511-18820/
[50] Financial Express. Studio Ghibli/ChatGPT trend (2025-03-30). https://www.financialexpress.com/trending/studio-ghibli-godfather-net-worth-2025-did-chatgpt-affect-hayao-miyazakis-million-dollar-empire/3793063/
[51] Medium. How X Became Embedded in Japan's Digital Fabric (2025-04-01). https://medium.com/@unsignedint/how-x-became-embedded-in-japans-digital-and-social-fabric-78c410f325d3
[52] 80.lv. TEGAKI human-only platform launch (2026-01-16). https://80.lv/articles/pixiv-without-ai-slop-but-with-ai-code-new-japanese-platform-faces-backlash-soon-after-release

## Sources cited from art learning paths (dim07)

[1] drawabox.com. https://drawabox.com/lesson/0
[2] guruscoach.com. https://www.guruscoach.com/drawabox-review/
[3] trtc.io. https://trtc.io/blog/details/online-art-classes
[4] psdly.co.uk. https://www.psdly.co.uk/cubebrush-art-school-by-marc-brunet-all-terms
[5] drawabox.com. https://drawabox.com/r/artfundamentals/post/j2qdqo
[6] vincentduncombe.com. https://vincentduncombe.com/review-proko-figure-drawing-fundamentals/
[7] artignition.com. https://artignition.com/proko-anatomy-course-review/
[8] ctrlpaint.com. https://www.ctrlpaint.com/educators
[9] ctrlpaint.com. https://www.ctrlpaint.com/library
[10] animeartacademy.com. https://animeartacademy.com/
[11] mxj.myanimelist.net. https://mxj.myanimelist.net/animeartacademy/
[12] trustpilot.com. https://www.trustpilot.com/review/animeartacademy.com
[13] classcentral.com. https://www.classcentral.com/course/udemy-anime-academy-characters-and-illustrations-68851
[14] enhancedrawing.com. https://enhancedrawing.com/how-long-does-it-take-to-learn-to-draw-anime/
[15] drawingacademy.com. https://drawingacademy.com/how-long-does-it-take-to-learn-drawing-skills
[16] linkedin.com. https://www.linkedin.com/pulse/how-long-does-take-acquire-new-skill-10000-hour-rule-malik-aaqib
[17] vitruvianstudio.com. https://vitruvianstudio.com/blog/how-long-did-that-take-you-and-other-questions-about-learning-to-draw/
[18] clipstudio.net. https://www.clipstudio.net/en/comics-manga/
[19] mangaplay.studio. https://mangaplay.studio/compare/mangaplay-studio-vs-clip-studio-paint
[20] mangabrush.com. https://www.mangabrush.com/post/the-15-best-manga-brushes-for-procreate-clip-studio-paint-photoshop-in-2026
[21] docs.krita.org. https://docs.krita.org/en/tutorials.html
[22] ngdblog.africa. https://ngdblog.africa/krita-for-beginners-start-digital-art-easily-in-2025/
[23] bjayers.com. https://bjayers.com/blog/9oOD/blender-npr-recreating-the-genshin-impact-shader
[24] yelzkizi.org. https://yelzkizi.org/render-anime-style-art-in-blender/
[25] meshy.ai. https://www.meshy.ai/blog/3d-character-creator
[26] panaches.app. https://panaches.app/media/best-character-creation-tools-2026/?lang=en
[27] qumge.com. https://qumge.com/zh/skills/flpbalada/my-opencode-config/deliberate-practice
[28] befreed.ai. https://www.befreed.ai/podcast/deliberate-practice-beyond-the-10000
[29] photes.io. https://photes.io/blog/posts/spaced-repetition-schedule-cheat-sheet
[30] maestrolearning.com. https://maestrolearning.com/blogs/how-to-use-spaced-repetition/
[31] programmer-art.org. https://programmer-art.org/learning-path.html
[32] reddit.com. https://www.reddit.com/r/learntodraw/comments/1tzao2f/complete_beginner_one_year_self_taught_progress/
[33] grailrunner.com. https://grailrunner.com/tag/illustration/
[34] academy.techpresso.co. https://academy.techpresso.co/prompts/chatgpt-prompts-drawing
[35] reddit.com. https://www.reddit.com/r/learntodraw/comments/1i6y7ba/does_anyone_use_chatgpt_or_other_ai_tools_for/
[36] thejournal.com. https://thejournal.com/articles/2025/08/07/the-brain-drain-how-overreliance-on-ai-may-erode-creativity-and-critical-thinking.aspx
[37] davidbader.net. https://davidbader.net/post/20250624-technewsworld/
[38] ctomagazine.com. https://ctomagazine.com/the-hidden-cost-of-ai-overreliance-are-we-outsourcing-human-intelligence/
[39] doi.org. https://doi.org/10.4236/jcc.2024.125005
[40] aiofm.info. https://aiofm.info/en/guides/controlnet-openpose-tutorial
[41] stable-diffusion-art.com. https://stable-diffusion-art.com/controlnet/
[42] croqui.art. https://croqui.art/blog/how-to-practice-gesture-drawing-and-the-best-free-tools/
[43] boardgamesart.com. https://boardgamesart.com/blog/board-game-illustration-costs-explained
[44] m.kylinmanufactory.com. https://m.kylinmanufactory.com/news/Costs_of_Manufacturing_A_Game/How_to_Calculate_the_Cost_of_Making_a_Card_Game.html
[45] fiverr.com. https://www.fiverr.com/resources/guides/costs/anime-illustrator
[46] kylingm.com. https://www.kylingm.com/card-game-cost/
[47] zsky.ai. https://zsky.ai/blog/ai-for-board-game-designers
[48] absolutelyskint.com. https://www.absolutelyskint.com/how-to-commission-an-artist-for-indie-work/
[49] rockpapershotgun.com. https://www.rockpapershotgun.com/latest-slay-the-spire-2-update-stops-you-having-over-a-billion-hp-while-tweaking-the-deckbuilders-mod-support
[50] proko.com. https://www.proko.com/community/topics/beginner
[51] artsideoflife.com. https://artsideoflife.com/art-challenges/
[52] quickposes.com. https://quickposes.com/
[53] plastic-pleasures.com. https://plastic-pleasures.com/2011/06/02/pixiv-becoming-alarmingly-english-friendly/

## Sources cited from mathematical optimization & ML features (dim08)

*[dim08, E#.#] keys refer to the evidence entries in research brief deckbuilder_dim08.md, listed below.*

[E1.1] Volz et al., GECCO 2016. https://arxiv.org/html/1603.03795v1
[E1.2] García-Sánchez et al., IEEE CIG 2016. https://jakubkowalski.tech/Projects/LOCM/literature/Garcia2016Evolutionary.pdf
[E1.3] Optimizing Hearthstone Agents using EA, arXiv 2410.19681 (2024). https://arxiv.org/html/2410.19681v1
[E1.4] Gravina et al., PCG through Quality Diversity, IEEE CoG 2019. https://quality-diversity.github.io/papers
[E1.5] Game Balancing via PCG + MDP (AAAI AIIDE). https://ojs.aaai.org/index.php/AIIDE/article/download/36856/38994/40933
[E1.6] Mixvale on StS2 telemetry/balance (2026-03). ; PC Gamer (2026-03-22). https://www.mixvale.com.br/2026/03/09/mega-crit-launches-slay-the-spire-2-early-access-with-new-co-op-mode-for-players-en/ ; https://www.pcgamer.com/games/card-games/mega-crit-responds-to-the-panic-over-slay-the-spire-2s-1st-balance-pass-saying-these-changes-are-the-first-of-many-no-change-is-necessarily-permanent/
[E1.7] metabot.gg StS2 card stats (2026-08). ; sts2.untapped.gg. https://metabot.gg/en/slay-the-spire-2/card/machine_learning ; https://sts2.untapped.gg/en/cards/defect/machine-learning
[E2.1] Summerville et al., PCGML, IEEE ToG 2018. https://arxiv.org/abs/1702.00539
[E2.2] Horswill, ASP for PCG (2022). ; Smith & Mateas. https://ceur-ws.org/Vol-3217/paper19.pdf ; https://adamsmith.as/papers/tciaig-asp4pcg.pdf
[E2.3] Rule Synergy Analysis using LLMs, arXiv 2508.19484. https://ar5iv.labs.arxiv.org/html/2508.19484
[E2.4] Khalifa et al., PCGRL (2020), via LiU survey. https://liu.diva-portal.org/smash/get/diva2:1988913/FULLTEXT02.pdf
[E2.5] Delarosa et al., RL Brush. ; LBS Unity package. https://par.nsf.gov/servlets/purl/10231866 ; https://ojs.aaai.org/index.php/AIIDE/article/download/27535/27308/31586
[E3.1] DDA comparison, CHI PLAY. ; Aalto hidden-vs-upfront DDA thesis (2025). https://dl.acm.org/doi/10.1145/3116595.3116623 ; https://aaltodoc.aalto.fi/items/940fd4e0-96c6-491a-8613-e0983008f1cf
[E3.2] Abbasi, Day-0 churn thesis (2026). ; Runge et al. https://oulurepo.oulu.fi/bitstream/handle/10024/63513/nbnfioulu-202606164365.pdf ; https://arxiv.org/pdf/1607.03202v1
[E3.3] UvT StS win-prediction thesis. ; sts-win-prediction. http://arno.uvt.nl/show.cgi?fid=169629 ; https://github.com/JoeyRussoniello/sts-win-prediction
[E4.1] Aalto curiosity-driven QA thesis. https://aaltodoc.aalto.fi/bitstreams/61e51a64-1de6-451c-aace-0c4fc443baa4/download
[E4.2] altitud.io RL playtesting use case (2026-07). https://altitud.io/use-cases/rl-automated-game-playtesting
[E4.3] Vieira et al., DRL for CCG battling (2022). ; ByteRL exploitability. https://homepages.dcc.ufmg.br/~ronaldo.vieira/assets/pdf/sbgames-2022.pdf ; https://arxiv.org/html/2404.16689v1
[E4.4] StS ML project. ; STS2MCP. ; ClawTheSpire. ; SlayTheSpireAI. https://milesoram.github.io/slay-the-spire-ml-project.html ; https://github.com/Gennadiyev/STS2MCP ; https://github.com/dbyrne/ClawTheSpire ; https://github.com/AdrianNO1/SlayTheSpireAI
[E5.1] github.com. https://github.com/JoeyRussoniello/sts-win-prediction ; https://github.com/topics/slay-the-spire-2
[E5.3] Young, Hearthstone deck generation thesis (2022). https://digitalcommons.trinity.edu/compsci_honors/63/
[E6.1] Godot RL Agents, arXiv 2112.03636. https://arxiv.org/abs/2112.03636 ; https://github.com/edbeeching/godot_rl_agents
[E6.2] ONNX Runtime docs. ; Sentis vs ONNXRuntime. https://onnxruntime.ai/docs/ ; https://discussions.unity.com/t/sentis-vs-onnxruntime/299328
[E6.3] GameAnalytics Godot SDK. ; Unity Asset Store listing. https://godotengine.org/asset-library/asset/5162 ; https://assetstore.unity.com/packages/sdk/gameanalytics-fast-free-game-analytics-1501035
[E6.4] gamineai LLM dialogue fallback guide (2026-05). ; gigagpu NPC GPU (2026-04). ; kanopylabs limits (2026-08). https://gamineai.com/blog/your-first-llm-npc-dialogue-system-hard-fallback-net-unity-godot-2026-beginner-build ; https://gigagpu.com/game-npc-dynamic-dialogue-gpu/ ; https://kanopylabs.com/blog/ai-for-gaming-npc-generation-qa-live-ops
[E6.5] Gridly AI-assisted LQA (2026-08). https://www.gridly.com/blog/ai-assisted-game-lqa-transformation-localization-quality-assurance/
[E7.4] viblo.asia Practitioner's Guide (2026-07). https://viblo.asia/p/building-social-games-with-ai-the-practitioners-guide-37LdegqDVov

## Sources cited from monetization & marketing (dim09)

[1] Rhys Elliott (Alinea Analytics), LinkedIn, May 14, 2026. https://www.linkedin.com/posts/rhyselliott_roguelikes-have-generated-almost-500m-on-activity-7460730388064239616-qQdI
[2] Icon Era / rec0ded88 roguelike DLC statistics (Alinea data), Sept 2026. https://icon-era.com/statistics/roguelike-sales/ ; https://rec0ded88.com/statistics/roguelike-genre/
[3] Fextralife. "Slay the Spire 2 is crushing AAA giants with 5 million copies sold," Apr 6, 2026. https://fextralife.com/slay-the-spire-2-steam-sales-march-record-data/
[4] ActivePlayer, Mar 29, 2026. https://activeplayer.io/slay-the-spire-2-just-became-the-most-played-roguelike-in-steam-history/
[5] EarnifyHub. "How to Make Money as an Indie Game Developer in 2026," May 2026. https://earnifyhub.com/gaming/indie-game-developer-income-guide-2026
[6] GameDevProducer, Steam Wishlist Calculator. https://gamedevproducer.com/steam-wishlist-to-sales/
[7] Stray Spark Studio. "Publisher vs Self-Publishing Your Indie Game in 2026," Mar 25, 2026. https://www.strayspark.studio/blog/publisher-vs-self-publishing-indie-game-2026
[8] GitNux, Indie Game Industry Statistics, June 2026. https://gitnux.org/indie-game-industry-statistics/
[9] InvestGame. "TruFin/Playstack: Strategic Exit to IMC," June 1, 2026. https://investgame.net/news/trufin-playstack-strategic-exit-to-integrated-media-company/
[10] Mashable. "Adult Creators Are Still Getting Debanked," Jan 30, 2026. https://in.mashable.com/sex-dating-relationships/105251/adult-creators-are-still-getting-debanked-but-it-doesnt-just-impact-them
[11] Noisy Pixel. "itch.io Begins Re-indexing Free NSFW Games," July 31, 2025. https://noisypixel.net/itchio-nsfw-games-indexing-stripe-issue/
[12] Niche Gamer. "SubscribeStar quietly amends content policies," Mar 11, 2026. https://nichegamer.com/subscribestar-quietly-amends-content-policies-to-comply-with-payment-processor-censorship/
[13] SexTechGuide. "SubscribeStar Adult Tightens Its NSFW Rules," Mar 16, 2026. https://sextechguide.com/adult-creators/subscribestar-adult-content-bans-payment-processor-pressure/
[14] Stack Influence. "Top 10 Patreon Earners in 2026," Jan 26, 2026. https://stackinfluence.com/blog/top-10-patreon-earners
[15] GeneralistProgrammer. "How to Start an Indie Game Development Business (2026)," June 17, 2026. https://generalistprogrammer.com/tutorials/indie-game-development-complete-business-guide-2025
[16] Automaton West. "Games on Steam can no longer be updated with NSFW content post-launch," Sept 19, 2025. https://automaton-media.com/en/news/games-on-steam-can-no-longer-be-updated-with-nsfw-content-post-launch-but-valve-isnt-the-problem-developer-says/
[17] ResetEra thread on Steam adult-patch discussion bans (MangaGamer statement), Nov 2017. https://www.resetera.com/threads/steam-not-allowing-official-discussions-of-adult-patches-for-18-games.5214/page-2
[19] games-stats.com, Top NSFW games by Steam revenue. https://games-stats.com/steam/?tag=nsfw
[20] IndieMarketSpy, NSFW tag Steam stats. https://indiemarketspy.com/steam/tag/nsfw
[21] ICO Partners (Thomas Bidaux). "Kickstarter & Video Games in 2025," Feb 5, 2026. https://medium.com/icopartners/kickstarter-video-games-in-2025-90f15c2fd7bd
[22] GameDev Reports. "Kickstarter in 2025 and before". https://gamedevreports.substack.com/p/kickstarter-in-2025-and-before
[23] Kotaku. "Kickstarter Reverts Controversial Ban On 'NSFW' Projects," May 19, 2026. https://kotaku.com/kickstarter-nsfw-rules-stripe-payment-processor-apology-2000697494
[24] Engadget. "Kickstarter Rolls Back Its Mature Content Policy After Outcry," May 20, 2026. https://www.engadget.com/2177414/kickstarter-mature-content-policy-stripe/
[25] Immutable. "What's the average Steam wishlist conversion rate in 2026?," Apr 27, 2026. https://www.immutable.com/insights/steam-wishlist-conversion-rates
[26] SteamPageAnalyzer. "Steam Wishlist Conversion Rate: 12% on Day 1," Feb 21, 2026. https://www.steampageanalyzer.com/blog/steam-wishlist-conversion-rates
[27] SteamPageAnalyzer. "How Many Wishlists Before Launch? 7000 Floor," July 13, 2026. https://www.steampageanalyzer.com/blog/how-many-wishlists-before-launch
[28] Presskit.gg. "How to Get More Steam Wishlists Before Launch," Nov 28, 2025. https://presskit.gg/field-guides/how-to-build-steam-wishlist
[29] SteamPageAnalyzer. "Steam Page Conversion Rate: 8-12% Is Median," Mar 26, 2026. https://www.steampageanalyzer.com/blog/steam-store-page-conversion-benchmarks
[30] SteamPageAnalyzer. "Steam Next Fest Results: What Developers Actually Earn," Sept 15, 2026. https://www.steampageanalyzer.com/blog/steam-next-fest-results
[31] ziva.sh. "Steam Next Fest 2026: What the Data Actually Says," Apr 8, 2026. https://ziva.sh/blogs/steam-next-fest-2026
[32] Jon Hanson. "Steam Next Fest is built on conversion math," LinkedIn, Feb 23, 2026. https://www.linkedin.com/posts/jonhanson1_steam-next-fest-is-built-on-conversion-math-activity-7431714510521929728-sUZg
[33] Immutable. "Steam Capsule Art: Types, Sizes and Best Practices," May 8, 2026. https://www.immutable.com/guides/steam-capsule-best-practices
[34] SteamPageAnalyzer. "Steam Capsule Art: 5 Rules That Get Clicks," Jan 19, 2026. https://www.steampageanalyzer.com/blog/steam-capsule-design-guide
[35] How To Market A Game (Chris Zukowski). "How To Market Your Indie Game: A 10 Step Plan". https://howtomarketagame.com/2021/07/12/how-to-market-your-indie-game-a-10-step-plan/
[36] BySolopreneurs. "How Balatro Became a Viral Indie Game Hit," Feb 20, 2026. https://bysolopreneurs.com/how-balatros-turned-into-an-indie-hit/
[37] Metricus. "Indie Game Distribution and UA Painpoints 2025–2026," Apr 15, 2026. https://metricusapp.com/blog/indie-game-distribution-user-acquisition-painpoints-2025-2026/
[38] AuditSocials. "X (Twitter) Adult Content 2026," Mar 24, 2026. https://www.auditsocials.com/blog/x-twitter-adult-content-policy-2026-rules-guide
[39] CNET. "What to Know About X's NSFW Adult Content Policy," June 3, 2024. https://www.cnet.com/news/social-media/what-to-know-about-xs-nsfw-adult-content-policy-and-how-to-opt-out/
[40] Hobo.video. "Is NSFW Content Allowed on Discord?," Dec 26, 2025. https://hobo.video/blog/is-nsfw-content-allowed-on-discord/
[41] h-o-m-e.org. "Discord Rules: NSFW Content," Mar 2023. https://h-o-m-e.org/discord-tos-nsfw/
[42] directroute.us.com. "How to Combine NSFW Games with Social Experiences," Apr 19, 2026. https://directroute.us.com/how-to-combine-nsfw-games-with-social/
[43] WNHub. "Owner of Fandom and GameSpot preparing to acquire Playstack," May 29, 2026. https://wnhub.io/news/investment/item-50992
[44] TechTimes. "Balatro Publisher Playstack Acquired by IMC for $169M," May 31, 2026. https://www.techtimes.com/articles/317459/20260531/balatro-publisher-playstack-acquired-gamespot-fandom-parent-imc-169m.htm
[45] FirstLook. "50+ Indie Game Publishers That Fund Independent Games," Dec 9, 2025. https://firstlook.gg/blog/indie-game-publishers
[46] Promise Legal. "Game Publisher Agreement Guide for Indie Studios," July 10, 2026. https://blog.promise.legal/game-publisher-agreements-indie-studios/
[47] Playruo. "Game launch marketing strategy: the complete playbook," July 10, 2026. https://playruo.com/blog/game-launch-marketing-strategy-complete-playbook
[48] Immutable. "Steam launch conversion glossary," Aug 25, 2026. https://www.immutable.com/insights/steam-launch-conversion-glossary

## Sources cited from production planning (dim10)

[1] Seattle Indies Spotlight: Mega Crit Games. (Dec 2017). https://seattleindies.org/seattle-indies-spotlight-mega-crit-games/
[2] GDC Vault: 'Slay the Spire': Success through Marketability. (2019). https://www.gdcvault.com/play/1025667/-Slay-the-Spire-Success
[4] GameDeveloper: Slay the Spire 1.5M copies. (Mar 2019). https://www.gamedeveloper.com/business/after-a-worrisome-start-i-slay-the-spire-i-has-sold-more-than-1-5-million-copies
[5] Wikipedia: Slay the Spire II. https://en.wikipedia.org/wiki/Slay_the_Spire_II
[6] StratGG: StS2 Early Access FAQ. (Mar 2026). https://www.stratgg.com/guides/early-access/
[7] GameSpot: Why Is StS2 Being Review-Bombed?. (Apr 2026). https://www.gamespot.com/articles/slay-the-spire-2-is-fantastic-so-why-is-it-being-review-bombed/1100-6539724/
[8] GameRant: StS2 review-bombed again. (May 2026). https://gamerant.com/slay-the-spire-2-review-bombed/
[9] Wikipedia: Balatro. https://en.wikipedia.org/wiki/Balatro
[10] LocalThunk: The Balatro Timeline. (Mar 2025). https://localthunk.com/blog/balatro-timeline-3aarh
[11] GameDeveloper: Balatro dev says crunch is never the answer. (Sep 2025). https://www.gamedeveloper.com/production/-it-s-done-when-it-s-done-balatro-developer-localthunk-says-crunch-is-never-the-answer
[12] SteamPageAnalyzer: Famous Indie Game Development Budgets. (Jun 2026). https://www.steampageanalyzer.com/blog/famous-indie-game-development-budgets
[13] ProudlyGamer: What Indie Breakouts Actually Cost. (Mar 2026). https://proudlygamer.com/post/what-indie-breakouts-actually-cost
[14] LinkedIn: Shiny Shoe. https://www.linkedin.com/company/shiny-shoe
[15] Gamepressure: Mark Cooke (Shiny Shoe CEO) interview. (Nov 2025). https://www.gamepressure.com/newsroom/shiny-shoe-ceo-mark-cooke-explains-why-monster-train-needed-a-seq/zd8975
[16] Wildfrost presskit. https://www.wildfrostgame.com/presskit/
[17] Chucklefish: Announcing Wildfrost. (May 2022). https://chucklefish.org/blog/announcing-wildfrost/
[18] Raijin.gg: Wildfrost stats. (2026). https://raijin.gg/app/1811990/Wildfrost
[19] GameSensor: Wildfrost first-week sales. (Apr 2023). https://gamesensor.info/news/wildfrost_sales_first_week
[20] Wikipedia: Cobalt Core. https://en.wikipedia.org/wiki/Cobalt_Core
[21] TurnBasedLovers: Cobalt Core dev interview. (Mar 2024). https://turnbasedlovers.com/10-turns-interview/with-cobalt-core-devs/
[22] Limbus Company wiki: Project Moon. https://limbuscompany.wiki.gg/wiki/Project_Moon
[23] Gematsu: Chrono Ark. https://www.gematsu.com/games/chrono-ark
[24] Baidu Baike (EN): Chrono Ark. https://baike.baidu.com/en/item/Chrono%20Ark/3410756
[25] Gamalytic: Steam market report infographic. (Sep 2023). https://gamalytic.com/blog/steam-revenue-infographic
[26] GameWorldObserver: 41k games, half made ≤$500. (Oct 2023). https://gameworldobserver.com/2023/10/06/steam-stats-41k-games-last-3-years-half-made-500-or-less
[27] Overbaked Studio: Why Most Indie Games Fail on Steam. (Aug 2026). https://overbaked.studio/blog/why-indie-games-fail-on-steam/
[28] Mohit Mohan: The Invisible Game. (Apr 2026). https://www.linkedin.com/pulse/invisible-game-mohit-mohan-jbgpc
[29] GameWorldObserver: VG Insights indie revenue 2024. (Oct 2024). https://gameworldobserver.com/2024/10/16/indie-games-revenue-steam-vs-aaa-titles-vg-insights
[30] GameDiscoverCo: Why did this excellent roguelike deckbuilder fail to scale? (Bramble Royale). (Apr 2025). https://newsletter.gamediscover.co/p/why-did-this-excellent-roguelike
[31] GameWorldObserver: GameDiscoverCo EA vs 1.0 revenue. (Dec 2025). https://gameworldobserver.com/2025/12/10/according-to-gamediscoverco-most-games-on-steam-earn-less-after-leaving-early-access-than-they-do-at-launch
[32] Viverse: Early Access Games in 2026. (May 2026). https://news.viverse.com/post/early-access-games-2026
[33] GTS.TU: Indie Game Postmortem Lessons. (Jun 2026). https://gtstu.com/indie-game-postmortem-lessons/
[34] GTS.TU: How Long Does It Take to Make an Indie Game?. (Jun 2026). https://gtstu.com/how-long-does-it-take-to-make-an-indie-game/
[35] FeatureUpvote: 23 Early Access tips. (Aug 2024). https://featureupvote.com/blog/early-access-tips/
[36] GamineAI: Weekly hotfix cadence analysis. (May 2026). https://www.gamineai.com/blog/weekly-hotfixes-are-not-always-safer-contrarian-small-team-live-ops-cadence-2026
[39] How To Market A Game: Next Fest wishlist benchmarks. (Mar 2025). https://howtomarketagame.com/2025/03/26/benchmarks-how-many-wishlists-can-i-get-from-steam-next-fest/
[41] CreatorScout: Influencer outreach timing. (Jul 2026). https://www.creatorscout.dev/guides/when-to-start-influencer-outreach-for-your-indie-game
[42] SeeIndie: Steam Next Fest October 2026. (Oct 2026). https://seeindie.com/blog/steam-next-fest/
[43] IGDA: Developer Satisfaction Survey 2023 Summary Report. (May 2024). https://igda-website.s3.us-east-2.amazonaws.com/wp-content/uploads/2024/05/01161842/2023-04-14_IGSA-DSS-2023_SummaryReport.pdf
[44] IGDA press release: DSS 2023. (May 2024). https://igda.org/news-archive/press-release-the-igda-and-western-university-release-2023-developer-satisfaction-survey/
[45] GDC 2025 State of the Game Industry Report (PDF). (2025). https://investgame.net/wp-content/uploads/2025/03/0794a269-d5c4-4994-9bcf-8c5730d0815e_2025_GDC_State_of_the_Game_Industry_report-1.pdf
[46] Clowdr.dev: Indie Game Postmortem Patterns (burnout). (May 2026). https://clowdr.dev/en/logbook/indie-game-postmortem-patterns
[47] Twine: Game Composer Pricing. (Sep 2025). https://www.twine.net/blog/game-composer-pricing/
[48] Ninichi Music: Indie game composer costs. https://ninichimusic.com/blog/understanding-how-much-an-indie-game-music-composer-costs
[49] Berklee: How to Price Game Music. (2021). https://online.berklee.edu/takenote/gaming-music-how-to-price-composition-work/
[50] GameSoundCon: Indie game composing rates. https://www.gamesoundcon.com/post/2016/03/11/becoming-a-game-music-composer-what-should-i-charge-for-indie-games
[51] Whimsy Games: Game Art Outsourcing Guide. (Mar 2026). https://whimsygames.co/blog/the-complete-guide-to-game-art-outsourcing-costs-timelines-and-how-to-choose-a-studio/
[52] RocketBrush: Game Art Outsourcing Prices 2025. (May 2025). https://rocketbrush.com/blog/game-art-outsourcing-prices-complete-pricing-breakdown
[53] LemmaSoft: anime sprite commission listing. https://lemmasoft.renai.us/forums/viewtopic.php?t=65642
[54] Game-Ace: 2D game art outsourcing. https://game-ace.com/2d-game-art-outsourcing/
[55] AutoAE: Indie launch trailer cost table. (May 2026). https://autoae.online/blog/how-to-make-indie-game-launch-trailer-without-after-effects
[56] IndieGameTrailers.com. https://indiegametrailers.com/
[57] Fiverr: Steam capsule art gigs. (2026). https://www.fiverr.com/gigs/steam
[58] 2DWillNeverDie: How much do sprites cost? https://2dwillneverdie.com/blog/how-much-do-sprites-cost/
[59] GameDevOutsourcing: Game Localization Cost Guide 2026. (Jun 2026). https://www.gamedevoutsourcing.com/blog/game-localization-cost-guide
[60] LocalizeYourApp: Game Localization Cost 2026. (Aug 2026). https://localizeyourapp.com/blog/game-localization-cost
[61] Pangea: Indie localization on a budget. (Apr 2026). https://www.pangea.global/blog/how-indie-studios-localize-on-a-tight-budget/
[62] Artlangs: Cost-effective indie localization. (May 2026). https://artlangs.com/news-detail/Cost-Effective-Localization--for-Indie-Game-Developers
[63] GameDevOutsourcing: QA outsourcing costs. (Oct 2026). https://www.gamedevoutsourcing.com/answers/game-qa-outsourcing
[64] Juego Studio: Indie Game Development Cost 2026. (Sep 2026). https://www.juegostudio.com/blog/indie-game-development-cost
[65] SteamPageAnalyzer: Indie game development costs. (Mar 2026). https://www.steampageanalyzer.com/blog/indie-game-development-costs
[66] Studio Showdown: Indie game budgeting 2026. (May 2026). https://studio-showdown.com/how-to-budget-for-an-indie-game-the-2026-founders-guide/
[67] Innovecs: Cost to Build an Indie Game 2026. (Sep 2026). https://www.innovecsgames.com/blog/indie-game-development-cost/
[68] Polygon: Adult NSFW games pulled from itch.io/Steam. (Jul 2025). https://www.polygon.com/news/615910/itchio-steam-sex-adult-games-delisting-pulled-vice-controversy/
[69] Kotaku: Mastercard denies pressuring Steam. (Aug 2025). https://kotaku.com/mastercard-denies-pressuring-steam-to-censor-nsfw-games-2000614393
[70] GamingAmigos: Timeline of Steam/itch adult game bans. (Jul 2025). https://www.gamingamigos.com/post/timeline-steam-itch-io-adult-game-bans
[71] Otaku USA: IGDA statement on NSFW delistings. (Aug 2025). https://otakuusamagazine.com/international-game-developers-association-on-nsfw-delistings-financial-institutions-are-now-influencing-which-stories-can-be-told/
[72] SteamPageAnalyzer: The Median Steam Game in 2026 (pricing). (Sep 2026). https://www.steampageanalyzer.com/blog/median-steam-game-2026

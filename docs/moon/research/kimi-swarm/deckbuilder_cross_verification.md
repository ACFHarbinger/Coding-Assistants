# Cross-Verification — Roguelike Deckbuilder Project Research
Date: 2026-10-10. Dims: dim01–dim10 under /mnt/agents/output/research/.

## High Confidence (≥2 dimensions converging, independent sources)
1. **Genre demand is at an all-time high.** StS2 EA: 575k peak CCU, 3M copies week 1, ~$141.7M Steam gross / 7.1M copies in 4 months (Alinea, Jul 2026; corroborated by Sensor Tower) [dim01]; roguelike Steam gross ~$400M 2025 (+80% YoY) → ~$500M 2026 [dim01, initial landscape scan].
2. **Desktop-first, mobile-second is the validated path.** Balatro mobile $1M wk1 / $9M+ IAP by Jan 2025 / ~$21.3M lifetime [dim01, dim03]; premium mobile only works with established PC brand [dim01]; mobile stores have NO adult tier [dim03].
3. **Steam build must be strictly SFW; adult content as separately-reviewed DLC or off-platform patch.** Steam banned adding NSFW via updates post-release (DLC-only) [dim02]; app stores ban adult outright [dim03]; payment-processor pressure (Collective Shout → Visa/MC, July 2025) is the systemic risk [dim02, dim09, dim10]. Karryn's Prison (~$6.5M gross, dual Steam/DLsite) validates the model [dim01, dim02].
4. **Godot 4.x is the right engine bet.** StS2 shipped on Godot (Mar 2026) after MegaCrit left libGDX/Unity; Godot mobile matured 2025-26; GDScript-first (C# mobile export experimental); Unity 6 fallback [dim04]. MCP tooling exists for Godot (Coding-Solo godot-mcp) and Unity [dim04, dim05].
5. **Anime aesthetics overperform with APAC audiences.** Chrono Ark ~80% non-English reviews (CN/KR/JP); Library of Ruina ~$14-15M; zh-Hans is highest-ROI localization (StS ~30% sales from China) [dim01, dim10].
6. **Pricing $15–25 premium.** $15–19.99 deckbuilders reach 1,000-review status at 22.7% vs 1.4% at $5–9.99 [dim01]; StS2 $24.99 EA [dim09].
7. **Wishlist math.** ~0.11–0.15× wishlist→week-1 conversion; viability targets ~5K (floor) / 8K+ wishlists; Next Fest amplifies but doesn't create demand [dim09, dim10].
8. **Tiny teams win this genre repeatedly; timelines 2.5–3 years.** StS1 (2 ppl), Balatro (solo 2.5y), Wildfrost (2 ppl, ~3y) [dim01, dim10].
9. **Headless simulator is the keystone ML artifact** enabling autoplay bots, evolutionary balance search, regression testing [dim08]; consistent with deckbuilder architecture consensus (data-driven cards, seeded RNG) [dim04].
10. **Artist-in-the-loop AI pipeline is production-real.** krita-ai-diffusion (control layers, live paint), ControlNet/IP-Adapter/self-trained LoRA, Krita/Blender/ComfyUI MCP servers exist today [dim06]; human authorship required for copyright (USCO Jan 2025; Thaler cert denied Mar 2026) [dim06]; Steam AI disclosure mandatory for player-consumed AI art (Jan 2026) [dim05, dim06].

## Medium Confidence (single authoritative source or tracker estimates)
- Mid-tier sales figures (Wildfrost ~266k, Griftlands ~852k, Astrea, Cobalt Core) — tracker estimates (Gamalytic/Raijin/VG Insights) [dim01].
- Steam adult sector ~$200–250M/yr (SpicyGaming aggregation) [dim01].
- GameDevBench agent performance splits (51% gameplay logic vs 32% graphics/UI) [dim05].
- Spine/Live2D runtime integration specifics per engine [dim04].
- Blender MCP "works for prototyping, not production" assessment [dim05, dim06 — consistent, medium].

## Conflict Zones & Resolution
1. **AI coding productivity: METR RCT (2025): -19% slower for experienced devs on familiar codebases vs vendor studies +21–56%.** RESOLVED: effects are context-dependent — seniority of reviewer + task structure determine outcomes; METR 2026 follow-up suggests real gains from newer tools. Report presents both sides with tiered-usage recommendation [dim05].
2. **Astrea sales estimates differ ~3× across trackers.** UNRESOLVED — flagged; not load-bearing for plan [dim01].
3. **Market CAGR forecasts diverge 6–14%** (Mordor/QYResearch/Dataintelo/MarketIntelo). RESOLVED as "structural growth agreed, magnitude uncertain" [dim01].
4. **StS2 sentiment:** record sales but ~58% recent reviews (Oct 2026, EA balance backlash). Temporal nuance, not contradiction — cautionary tale for EA cadence [dim01, dim10].
5. **Nutaku economics unobtainable** (search suppression); DLsite fee rate from dated (2011) source. FLAGGED as evidence gaps; plan avoids depending on them [dim02, dim03].
6. **itch.io paid NSFW status:** reindexed free NSFW only; paid NSFW still unreindexed as of mid-2026 — treat itch.io as demo/free-patch channel only [dim02].

## Phase 5 disposition
Conflicts 2–5 do not change any recommendation; conflict 1 resolved via literature reconciliation. No additional validation agents required.

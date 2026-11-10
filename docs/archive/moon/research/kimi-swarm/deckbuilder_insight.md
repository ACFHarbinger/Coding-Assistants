# Cross-Dimension Insights — Roguelike Deckbuilder Project
Derived from dims 01–10; none of these are stated in any single dimension file.

## Insight 1 — The adult-content constraint is actually a *product architecture* decision, not just a distribution one.
Derived from: dim02 (Steam bans post-release NSFW updates; DLC-only, separately reviewed), dim03 (mobile/console have zero adult tolerance), dim09 (adult funding rails deprivable).
Because adult cosmetics must live in a *separately reviewed DLC or off-platform patch*, the game must be architected from day one with a **content-gated cosmetic layer** (modular cosmetic manifest, clean SFW/NSFW asset separation, feature flags). Retrofitting this separation into a codebase is far costlier than designing it in. This converts a policy risk into a concrete engineering requirement for the MVP.
Implications: architecture milestone in Phase 0; also enables the SFW mobile SKU to fall out naturally as a build variant.
Confidence: high.

## Insight 2 — The user's ML/optimization background is the mechanical "hook" the saturated genre demands — if it ships as a *visible* feature, not just backend plumbing.
Derived from: dim01 (314 deckbuilders in 2026, "StS-clone fatigue", every breakout had a one-sentence hook; anime styling alone insufficient), dim08 (headless simulator → evolutionary balance search, run-strength models, run coach), dim10 (Bramble Royale: proven devs flop without a hook).
Market analysis says a hook is mandatory; ML research says a small team with ML expertise can build features (balance-at-scale, chess.com-style run coach, data-driven difficulty tiers) that big competitors won't bother with. The bridge: market the ML itself ("a deckbuilder balanced by evolutionary search over millions of simulated runs", "post-run coach") as part of the game's identity — a hook category competitors cannot copy without the same skill stack.
Confidence: high.

## Insight 3 — "Learn art" and "ship a game" timelines are compatible only under the hybrid asset strategy — and StS proves rough art doesn't block success.
Derived from: dim07 (~700–800 cumulative hours / 12–24 months to competent anime illustration; $6k–25k to outsource a ~100-card game), dim10 (2.5–3yr dev timelines; StS shipped with placeholder-tier art), dim01 (Chrono Ark anime audience cares about consistency, not AAA polish).
A 12–24 month art learning curve roughly matches the pre-EA development window of a part-time 2.5–3 year project. The resolution: self-draw card frames/UI/simple illustrations as the learning deliverable (placeholder-then-improve, à la StS), commission 2–5 key-art pieces (capsule art, main characters) for marketing surfaces. This makes art learning *load-bearing for the game* (motivation) while keeping marketing quality outsourced.
Confidence: high.

## Insight 4 — The same MCP/agent infrastructure serves both coding and art, so investment compounds — but the copyright-protective workflow is also the skill-building workflow.
Derived from: dim05 (Godot MCP, spec-driven agentic coding, AGENTS.md discipline), dim06 (Krita/ComfyUI/Blender MCP servers, USCO human-authorship requirement), dim07 ("draw first, AI second" rule; MIT EEG study on cognitive offloading).
One agent harness (Claude Code/Codex CLI + MCP servers + provenance discipline) drives scene-tree edits in Godot AND layer operations in Krita AND ComfyUI batch jobs. Meanwhile the legally safest art workflow (documented human creative contribution: human thumbnail → human lineart → AI assist → human overpaint, retain process files) is *also* the workflow that maximizes art skill acquisition. Legal risk mitigation, Steam-disclosure positioning, and skill growth all point to the same pipeline design. "Keep process evidence" doubles as marketing content (timelapses, devlogs).
Confidence: high.

## Insight 5 — Payment-processor risk is systemic and recurring, so revenue must be architecturally redundant, not just platform-diverse.
Derived from: dim02 (Mastercard Rule 5.12.7 applied opaquely via intermediaries; DLsite lost Visa/MC entirely, survives on JCB/points), dim03 (DLsite rails suspended since Apr 2024), dim09 (SubscribeStar capitulated Mar 2026; Kickstarter whiplash May 2026; Patreon/SubscribeStar = deprivable infrastructure).
Every adult-adjacent revenue channel shares the same upstream chokepoint (card networks + their intermediary processors). Platform diversity (Steam + itch + DLsite) does NOT equal payment diversity. The resilient pattern is: SFW Steam premium as the primary engine (processor-safe), adult DLC/patch revenue routed through channels with demonstrated survival under pressure (DLsite's JCB/points model, direct high-risk processor), and community funding treated as bonus, never as rent money.
Confidence: high.

## Insight 6 — The competitive window is "post-StS2 halo, pre-saturation": launch EA target 2028–2029 is evidence-aligned.
Derived from: dim01 (StS2 halo lifting genre players — MT2 daily players rose post-StS2; Sensor Tower expects AAA entry; 314 releases in 2026 growing +93% YoY), dim10 (realistic part-time solo timeline 3–4 yrs, full-time 2–2.5 yrs, 3-person 15–18 months).
Genre demand is rising but supply is rising faster; the halo from StS2 is lifting *all* deckbuilders' floors today. A 1–3 person team starting late 2026 realistically ships EA in 2028–2029 — still inside the growth window per all forecasts, but the differentiator bar will be higher. Implication: do not compress scope to rush; instead lock the hook + art pipeline early, and use the simulator (Insight 2) to run balance dev at machine speed, which is where a tiny team buys back calendar time.
Confidence: medium-high.

## Insight 7 — Telemetry + simulator = the only affordable "live-ops" for a 1–3 person team, and it directly mitigates the genre's #1 EA failure mode (balance backlash).
Derived from: dim08 (GBM win-probability models at 72.9% accuracy on StS data; agent regression testing 5× faster bug discovery; opt-in difficulty adaptation), dim10 (StS2 review-bombing over EA balance nerfs; EA cadence/burnout risks).
The biggest documented post-launch risk for this exact genre is balance-change backlash during EA. A simulator-backed, telemetry-validated balance process (test every patch against thousands of bot runs before shipping; publish balance notes with data) is both the cheapest QA and the strongest community-trust tool available — turning the user's ML skills into reputational armor during the riskiest phase.
Confidence: medium-high.

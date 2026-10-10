**Anime roguelike deckbuilder: production, business, and artist-led AI plan**

**Prepared for Afonso Fernandes · Research cutoff: 10 October 2026**

This plan is for a 1–3 person team making an original anime-style roguelike deckbuilder, initially for desktop, with optional adult cosmetics and a possible later mobile edition. It treats learning digital art as a real project goal with allocated time. It assumes no existing audience, publisher deal, finished art pipeline, or validated game prototype.

**Decision in one paragraph.** Build a premium, offline-first, 2D PC game whose combat stands on its own. Use one codebase with independently packaged, honestly disclosed content editions: a clean main game and an optional adult PC pack/edition only where approved. Establish that distribution route before investing heavily in adult assets. Start with Godot/GDScript unless C# and mobile delivery outweigh its advantages; then choose Unity. Put mathematical optimization and ML first into internal balance/QA and art tooling. Use Krita plus controlled diffusion, Blender for reusable pose/lighting references, and a narrowly scoped MCP bridge. For a two-person team, the most useful partner is an experienced artist/technical artist, not another generalist programmer.

**How to read the evidence.** [S1]–[S50] refer to linked sources at the end. “Observed” means a retrieved count or published report, not an audited sales ledger. “Estimate” means a third-party model. “Forecast” means a published projection. All budgets, conversion rates, schedules, content targets, and acceptance gates below are planning assumptions—not industry averages or promises. Tool capabilities were checked in documentation; no engine, plugin, model, or game was installed or benchmarked for this report.

**1. The decisions to make before production**

| Decision | Working default | What would change it |
|---|---|---|
| Commercial objective | A sustainable first premium release plus reusable skills/tools | If learning is primary, reduce scope and preserve outside income |
| Adult content | Optional fixed cosmetics for clearly adult fictional characters; gameplay identical across editions | If explicit content is the core purchase motivation, choose the adult-first route |
| Platforms | Windows first; test Linux/Steam Deck early; mobile later | A funded mobile publishing agreement or strong mobile audience |
| Visual production | 2D portraits/cutouts, limited animation, excellent UI/VFX | A skilled 3D artist joins with an existing pipeline |
| Team | Programmer/designer + artist/technical artist; specialist contractors | Solo requires a smaller cast and art direction help |
| Engine | Godot with GDScript | Choose Unity when C# ecosystem and mobile integrations are decisive |
| Business model | Premium base game; fixed-price cosmetics; later substantive expansion | A publisher funds a different model with credible distribution |
| AI use | Development-time assistance; curated assets and data | Runtime AI must separately prove value, economics, and policy fit |
| Research allocation | At most 10% of production time before the vertical slice | A tool proves measurable repeated savings |
| Personal art study | 6–8 hours weekly inside the project schedule | Part-time availability requires a smaller game or longer calendar |

Do not assume that “SFW” is an official rating. A non-explicit but strongly sexualized outfit can still create store-policy or marketing issues. Define three internal content tiers: clean; suggestive/non-explicit; explicit adult. Have stores assess representative final-quality examples rather than an ambiguous written description.

**2. Market evidence: opportunity and competition**

The evidence supports a viable genre with significant demand and rapidly increasing supply. It does not support a defensible market-size estimate for the intersection of anime, roguelike deckbuilding, adult cosmetics, and AI-assisted production.

| Metric | Period | Figure | Classification and interpretation |
|---|---|---:|---|
| Global game revenue | 2025 | $201.6B; +9.1% YoY | Newzoo revised estimate, published June 2026 [S1] |
| PC game revenue | 2025 | $43.6B; +12.0% | Newzoo estimate; all PC games, not deckbuilders [S1] |
| Mobile game revenue | 2025 | $113.3B; +10.7% | Newzoo estimate; not evidence that premium mobile is easy to sell [S1] |
| Global game revenue | 2028 | $234.4B; 5.1% CAGR from 2025 | Newzoo forecast, subject to revision [S1] |
| Earlier 2025/2028 outlook | September 2025 publication | $188.8B / $206.5B | Superseded forecast vintage; do not mix with the revised series [S2] |
| Steam game releases | 2023 / 2024 / 2025 | 14,020 / 18,449 / 21,256 | SteamDB snapshot retrieved for this report [S3] |
| Steam roguelike-deckbuilder releases | 2023 / 2024 / 2025 | 88 / 158 / 225 | Current tag-filtered SteamDB snapshot [S4] |
| Steam roguelike-deckbuilder releases | 2026 year to date | 314 | Partial-year count; not a full-year forecast [S4] |
| Steam indie share of full-game revenue | Through 30 September 2024 | 48% | VGI estimate with a broad “indie” definition [S5] |
| Balatro cumulative sales milestone | January 2025 | Over 5M units | Publisher announcement; a breakout, not a typical outcome [S6] |
| Slay the Spire 2 launch milestone | March 2026, first week | 3M units | Developer announcement; established franchise [S7] |

Historical SteamDB totals can change with catalog maintenance and tagging. Genre counts are a supply indicator; tags overlap and are not a fixed taxonomy. Using this snapshot, releases in the genre increased about 80% in 2024 and 42% in 2025, calculated from 88, 158, and 225. Neither rate is a revenue-growth rate.

VGI's report includes very large productions such as Black Myth: Wukong and Palworld within its indie discussion. Its segmentation also omits games under 2,000 units in a relevant segment chart. Its “hobbyist” and “small team” sales bands must not be treated as the expected outcome of a new 1–3 person studio. [S5]

**Interpretation for this project:**

- **There is demand, but “Slay the Spire with anime art” is insufficient differentiation.** The player's reason to switch must be visible in a short combat clip.
- **The benchmark has moved.** Slay the Spire 2 is already available in Early Access, and Monster Train 2 is an existing competitor. Do not plan against a 2023 market with only the originals. [S7–S9]
- **Character appeal can support monetization.** Chrono Ark and NEOVERSE have cosmetic DLC. This validates a product pattern, not the profitability of your proposed explicit content. [S10–S11]
- **A smaller, coherent art direction can be commercially stronger than a large inconsistent cast.** This is a production judgment to test, not a reported statistical finding.
- **AI acceptance is a real collaboration and positioning issue.** GDC reports 52% of surveyed industry professionals view generative AI negatively, versus 30% in 2025 and 18% in 2024. These are professional opinions, not consumer purchase-intent statistics; the survey scope also broadened. [S12]

**2027–2029 outlook: scenario planning, not a made-up niche CAGR**

| Scenario | Working hypothesis | Leading evidence to monitor | Response |
|---|---|---|---|
| Favorable | Demand expands and your distinctive demo attracts a durable audience | Repeat play, organic wishlist growth, creator coverage that drives qualified traffic | Fund additional content and localization |
| Competitive/base | More launches divide attention; good games still need clear positioning | Weak impressions-to-visits despite strong playtests; similar competing concepts | Improve capsule/trailer and narrow the pitch before adding content |
| Adverse | Store/payment restrictions reduce adult reach, or AI process creates publisher/customer friction | Policy notices, rejected content samples, opt-out feedback | Keep clean edition viable; stop unapproved adult spend |
| Mobile opportunity | PC traction creates economical premium mobile demand | Player requests plus realistic port quotes and publisher interest | Port only against an explicit break-even case |
| Tooling opportunity | Your art bridge saves repeatable production time | Repeated external requests and measurable adoption | Consider a separate tooling product after the game pipeline works |

Do not extrapolate global market growth into your sales. The useful forecast is conditional: how many qualified players can this specific concept reach, and what does it cost to finish?

**3. Competitive positioning and research program**

| Comparable | What to study | Lesson or constraint |
|---|---|---|
| Slay the Spire / Slay the Spire 2 | Intent readability, card economy, meaningful choices, replayability | Compete through a specific new mechanic; avoid claiming equivalent breadth [S7–S8] |
| Monster Train 2 | Positional combat and synergy presentation | Spatial decisions can make a deckbuilder visibly distinct [S9] |
| Chrono Ark | Anime characters, party identity, narrative, cosmetic packs | Direct aesthetic/character comparator; its 2019–2024 Early Access span warns against copying its scope [S10] |
| NEOVERSE | Character-centered presentation and costume DLC | Another monetization reference; 3D costumes imply a different asset pipeline [S11] |
| Balatro | A concise mechanical premise and readable escalating combinations | The solo-origin success does not remove publishing, marketing, porting, or support work [S6] |
| A matched cohort of modest releases | Visibility, review complaints, release age, content scope | Necessary to counter survivorship bias; build this cohort before committing the full budget |

Steam's retrieved pages showed **English-language reviews**, for example 93% of 2,626 for Chrono Ark and 88% of 618 for NEOVERSE. These are not global review totals or sales. Prices varied by storefront currency. Do not derive revenue by multiplying those counts by a universal reviews-to-sales ratio. [S10–S11]

During the first two weeks, assemble a 30-title comparison dataset: 10 mechanically close titles, 10 anime/character-led titles, and 10 smaller recent releases with weak or moderate traction. Avoid selecting only favorites. Record app ID, launch and Early Access dates, current/base price and currency, review language/filter, art approach, run length, audience promise, content scale, accessibility, cosmetics, AI disclosure, and the source/time of every observation. Label estimates separately from developer disclosures. Manually code 10 positive and 10 negative reviews per title where available; do not pretend this is a representative consumer survey.

Interview or observe 15–20 target players across three groups: deckbuilder enthusiasts, anime-game buyers, and adults interested in optional cosmetics. Recruit from relevant communities with permission. Ask which combination matters, what would prevent purchase, and whether the same gameplay is attractive without adult assets. A sexual-content audience and a strategy audience can overlap without being interchangeable.

**4. Three game concepts and a scope-saving fallback**

These are original design proposals, not claims that their mechanics are unique in the entire market. Check close comparables before branding.

| Concept | Player-facing hook | How your background helps | Production cost |
|---|---|---|---|
| **A. Stance-weaving duelist — recommended first prototype** | Each card has two effects; switching stance changes the rest of the turn | Search for degenerate loops, evaluate risk/reward, generate teaching puzzles | Low–medium: one portrait can serve two states |
| **B. Two-character relay** | Swap between two adult characters sharing a hand; timing changes card roles | Combinatorial pair testing and synergy analysis | Medium–high: more portraits, animations, pair balance |
| **C. Three-slot timeline** | Place cards into a short visible timeline to redirect or delay enemy actions | Constraint solving and tactical search fit naturally | Medium: more UI/onboarding work; limit board size |
| **D. Compact challenge game** | A small sequence of tactical encounters with daily seeded variants | Solver-assisted scenario validation | Lowest: a viable first commercial or learning release |

Prototype A and either B or C for a maximum of two weeks each with placeholders. Choose based on observed replay behavior and clarity. Do not combine all three because each sounds interesting.

Recommended fictional framing: a small guild of visibly adult duelists traveling through a magical city or expedition. Character appeal comes from silhouette, personality, expressions, and recognizable combat styles. Optional costumes alter presentation only. Keep romance, if any, to short flavor scenes; a branching relationship simulator is a separate scope.

**Content targets for A, explicitly provisional**

| Milestone | Playable characters | Cards | Enemy types incl. bosses | Relics | Events | Environments |
|---|---:|---:|---:|---:|---:|---:|
| Greybox | 1 | 20–30 | 4–6 | 5 | 0–3 | 1 placeholder |
| Public-quality demo | 1 | 35–45 | 8–10 | 12–15 | 6–8 | 1 |
| First paid build | 2 | 80–100 | 20–24 | 30–40 | 15–20 | 2–3 |
| Two-person 1.0 target | 3 | 120–150 | 30–36 | 45–60 | 25–35 | 3 |

Card upgrades are variations, not extra unique cards in those counts. Reuse visual motifs for closely related cards. Target 25–40 minute full runs, immediate suspend/resume, and a useful first decision within the first few minutes. Test the actual duration rather than designing a quota of 100 hours of content.

At 1.0: one default costume per character, a few unlockable expression/palette variants, and at most one additional costume per character until throughput is proven. Adult variants should initially affect portraits or a small number of approved presentation assets, not every card, enemy, animation, and event.

**Scope exclusions for the first release:** multiplayer, PvP, a live economy, gacha, full voice acting, cinematic animation, dozens of romance routes, runtime image generation, a public mod marketplace, and mandatory accounts. These can each become a larger project than the combat game.

**5. Distribution and content avenues**

| Avenue | Advantages | Costs and constraints | Recommendation |
|---|---|---|---|
| **A. Clean/suggestive premium game** | Broadest potential PC/mobile distribution and creator coverage | Suggestiveness still needs policy/rating review | Best if mobile reach and broad publishing matter most |
| **B. Clean core + optional adult PC pack/edition** | Meets both audience interests; reusable gameplay | Separate review, packaging, support, and marketing; approval not guaranteed | Best fit for your stated combined goal, conditional on acceptance |
| **C. Adult-first premium PC game** | Clear promise to a specific audience | Narrower channels, payment exposure, limited mainstream/mobile options | Choose only if adult demand is validated as central |
| **D. Adult-first browser/service game** | Fast updates and direct customer relationships | Hosting, moderation, billing, fraud, ongoing content and support | Poor first fit for 1–3 people; reconsider only with a partner |

“Optional” does not mean exempt from disclosure or platform rules. A clean toggle is useful for player preference and streaming, but is not equivalent to a clean binary or clean store classification.

| Platform | Fit and economics | Content/AI implications | Proposed timing |
|---|---|---|---|
| **Steam** | Primary premium PC channel; $100 submission fee per product [S13] | Adult and AI content survey; payment-partner restrictions; no live-generated adult sexual content [S13–S14] | Demo and initial desktop launch |
| **itch.io** | Good for clean prototypes and direct community testing | Official 2025 updates document adult deindexing and later free-content reindexing; paid availability must be reconfirmed [S15] | Clean demo; not the assumed paid adult fallback |
| **Epic Games Store** | Current offer: 100% share of first $1M net revenue per product/year, then 88/12 [S16] | Pornography prohibited; favorable fee does not create demand | Secondary clean edition after demand |
| **GOG** | Additional PC distribution if accepted; developer onboarding required [S17] | Verify adult/AI fit and contract directly | After PC validation |
| **Nutaku** | Explicit adult publishing/distribution candidate with a pitch route [S18] | Confirm premium/offline fit, AI policy, approvals, territories, contract economics | Adult-route feasibility discussion before production |
| **DLsite** | Candidate for Japanese doujin/anime/adult audiences | Current primary AI rules could not be retrieved; classification, regional availability and settlement need direct confirmation [S19] | Conditional research avenue; zero forecast revenue until verified |
| **Apple App Store** | Later clean premium mobile edition | Overtly sexual/pornographic material prohibited [S20] | Post-PC launch, subject to port economics |
| **Google Play** | Later clean Android edition | Prohibits sexual gratification content and certain suggestive imagery; an age rating is not an exemption [S21] | Post-PC launch |
| **Direct website / Android APK** | Distribution independence and direct relationship | You own acquisition, updates, refunds, payment acceptance and jurisdiction review | Only with approved processor and sufficient demand |
| **Consoles** | Potential eventual audience expansion | Partner onboarding, certification, ratings, port support | Publisher/porting partner after success |

Stripe explicitly lists pornography and sexual-gratification media, including qualifying AI-generated content, among prohibited categories. A direct website with a standard checkout is therefore not a dependable adult business solution. Do not hide the business category from processors. [S22]

For B, use **one gameplay source tree, separate content manifests and deliverables**. Clean builds must physically omit explicit assets, thumbnails, galleries, references and access paths. Do not include an undisclosed unlocker, hidden webview, or remote switch. Submit the actual design of the pack/edition to each distributor; separate packaging is an engineering choice, not a guarantee of ratings or commercial separation.

Use a shared save schema with cosmetic fallbacks: an adult-only costume ID resolves to the ordinary outfit in a clean edition. Do not promise cross-store ownership or cross-platform purchases. Cross-save can be considered separately from content entitlements.

**Preproduction questions for every adult distributor:** Will you accept this exact depiction level? Pre-generated AI-assisted assets? What disclosure is required? DLC or separate SKU? Which territories? Which payment methods? What revenue share, refunds, reserves, payout delay, update review, removal procedure, and termination/export rights apply? Get answers for the specific product, not assumptions based on another game.

**6. Technology choices**

| Stack | Why choose it | Main drawback | Decision |
|---|---|---|---|
| **Godot + GDScript** | Good fit for a small 2D game; compact editable project; MIT-licensed engine [S23] | Some integrations need more ownership; performance must be measured | Default |
| **Godot + C#** | Strong typing, .NET tooling, reusable simulation library | Current docs describe mobile support as experimental; Godot 4 C# web export unsupported [S24] | PC-first alternative after a real mobile export spike |
| **Unity + C#** | Practical C# workflow and broad game/mobile tooling | Subscription eligibility, package maintenance, licensing dependence | Strong alternative when mobile/Live2D/integrations dominate |
| **Unreal + C++/Blueprints** | Suitable if 3D scenes become the central product | Excess editor/rendering scope for this 2D project; royalties under standard terms [S26] | Not recommended for the initial concept |
| **Custom framework / web-first engine** | Maximum control or a browser-native prototype | You build more UI, tooling, platform and asset infrastructure | Only with existing expertise and a specific distribution reason |

Unity's runtime fee was canceled. Current Personal eligibility uses a $200,000 revenue/funding threshold, with conditions; check current plans when the studio forms or raises funds. Do not repeat outdated claims that every install triggers a fee. [S25] Unreal's standard game terms generally use 5% royalty above $1M lifetime gross attributable product revenue, with exclusions/programs that need separate review. [S26]

**Two-week engine gate:** implement identical card selection, targeting, drag/click alternatives, text scaling, suspend/resume and an animated portrait. Export to Windows, test controller/Steam Deck, and install on one Android device. If iOS is likely, test on actual iOS hardware early using the required Apple build environment. Benchmark startup, memory, frame pacing, touch usability, build reproducibility and SDK friction. Choose once; avoid switching after the vertical slice.

**Recommended architecture**

- A deterministic simulation module owns battle state, action validation, effect resolution, RNG, rewards and run progression.
- Presentation consumes events such as damage, status changes and card movement. Animation completion must not determine combat outcomes.
- Content consists of versioned records: stable IDs, localized text keys, targeting, costs, effect primitives, asset IDs and content tier.
- Use a small effect vocabulary with explicit extension points. Building a universal visual scripting language is unnecessary.
- Saves contain schema version, content version, seed/RNG state, current state and migration metadata. Use atomic writes and recovery backups.
- Platform adapters implement achievements, cloud saves, controller integration and purchases. Core rules remain independent.
- Export/build scripts select approved asset manifests and check file hashes, missing references, localization coverage and edition boundaries.

With Godot/GDScript, run the authoritative simulation headlessly and expose a batched process interface to Python. With C#, a plain .NET simulation library/runner is an alternative. **Do not maintain a second Python implementation of combat** for ML; it will drift and invalidate balancing. Persist seeds, action traces, rules version and final state hashes for reproducible failures.

Version code and text data in Git; put large binary source art in a suitable large-file store with backups. Lock binary source files while edited, since layered art does not merge like code. Keep generated exports reproducible and separate from editable .kra/.blend originals.

**7. Desktop-to-mobile plan**

Make mobile-compatible decisions now; do the full port only after evidence supports it.

- Landscape first. Do not promise portrait mode without designing a separate layout.
- Tap-select/tap-target and inspect panels must work without hover. Dragging is optional, not required.
- Use device-independent touch target sizing, safe areas, scalable text and a compact combat log. Test in physical size, not only a large desktop viewport.
- Avoid conveying status through color alone; add icons, labels and shape cues.
- Save after validated actions or safe transitions. Test process kill, suspend, storage exhaustion, reinstall expectations and cloud conflicts.
- Load portraits/atlases on demand. Three hundred uncompressed 1024×1024 RGBA textures would occupy roughly 1.2 GB before mipmaps—do not equate compressed package size with runtime memory.
- Use a clean asset package for mobile. Accountless offline play should remain available.
- Freeze the content version for each release; a PC patch must not silently invalidate older mobile saves.

A planning allowance is **3–6 additional months** for a clean mobile port after stabilization, depending on UI readiness and staffing. Store-specific payments, privacy declarations, device testing, text input, lifecycle handling and support remain real work even when the engine exports successfully.

Start with premium purchase or a clean free demo with one full-game unlock. Defer advertising and recurring microtransactions. Cross-save adds identity, privacy, conflict and support work; Steam Cloud alone is not a cross-store account system.

**8. Mathematical optimization and ML: where they earn their cost**

| Application | Implementation approach | Value | Initial effort assumption | Priority |
|---|---|---|---|---|
| Legal-state and exploit tests | Property tests + random agents + invariant checks | Finds hangs, infinite loops, invalid transitions | 1–2 weeks incrementally | Essential |
| Balance simulation | Greedy/rule agents, then shallow search/MCTS | Screens broken content quickly | 2–4 weeks | High |
| Parameter tuning | Bayesian optimization/Optuna or evolutionary search over bounded values | Reduces manual parameter sweeps | 1–2 weeks after simulator | High |
| Encounter/route constraints | OR-Tools CP-SAT or ordinary combinatorial generation | Validates reward budgets and paths | 1–2 weeks if ordinary rules fail | Medium |
| Player telemetry analysis | Cohort summaries; uncertainty estimates; mixed effects where useful | Explains who struggles and why | Days initially | High after playtests |
| Asset catalog/quality checks | Palette checks, duplicate detection, retrieval, schema validation | Prevents consistency and provenance failures | 1–2 weeks | High after art samples |
| Tactical teaching puzzles | Search-generated candidate states, human curation | Distinctive optional feature | 2–4 weeks | Later |
| Optional hints/run analysis | Search over visible information; authored explanations | Accessible learning aid | 3–6 weeks | Later |
| RL policies | Train on the same simulation, benchmark against simpler agents | Possible broad exploit discovery | Uncertain, potentially months | Research budget only |
| Runtime generative narrative/art | Hosted or local model, guardrails and operations | Unproven need; high burden | Open-ended | Exclude from first release |

OR-Tools and Optuna are established options for the proposed internal workflows; the particular game applications above are design recommendations, not features supplied by those tools. [S37–S38]

A useful balance objective is multi-objective: penalize unintended dominance, unbounded loops, excessive turn length and inaccessible strategies, while preserving distinct archetypes and exciting combinations. Do not optimize every card toward equal win rate: rare combo pieces and beginner-friendly cards serve different purposes.

Protocol: keep fixed training and held-out seed sets; use multiple policies at several competence levels; pair simulations on the same seeds; report confidence intervals and effect sizes. At a 50% win rate, 1,000 independent runs give a simple binomial 95% interval of about ±3.1 percentage points. Reused seeds or correlated policies complicate that estimate. Millions of runs from one bad policy do not establish human balance.

Use agents that see only legal player information. An omniscient agent is useful as a separately labeled upper bound, not as a model of player experience. Strong bots can discover bugs or unnatural strategies; have a human reproduce important findings.

Raw “win rate when picked” is confounded by player skill, act, deck state and opportunity. Log offers as well as selections, and compare within relevant contexts. Start descriptive; do not call a correlation a causal balance effect. Keep challenge generation fixed before a run; do not secretly adapt enemies to counter a player's private deck.

A later technical differentiator could be a **constraint-aware daily challenge**: choose from curated encounters while satisfying bounds on solvability and strategy diversity. A simpler authored seed list may deliver the same user value sooner. The user-facing promise should be good challenges, not that a solver generated them.


**9. Art direction: choose a style that can be learned and shipped**

The initial art target should be **stylized anime illustration with clean silhouettes, controlled line weight, two- or three-value cel shading, and a small consistent palette**. Avoid starting with lavish painterly splash art, complex 3D characters, or frame-by-frame animation on every card.

Create an art bible before a large batch of assets: head/body proportions, facial construction, eye shapes, line hierarchy, material rules, light direction, palette, costume motifs, expression limits, background detail, UI spacing and examples at actual card size. Include explicit “does not fit” examples. Aim for consistency and readability rather than maximum detail.

Have an experienced artist create or critique one anchor character sheet and one final card illustration. Contract separately for commercial rights, editable source delivery, revisions, and any model-training rights; commissioning an image does not automatically grant training permission.

| Art approach | Advantages | Cost/risk | Best use |
|---|---|---|---|
| Hand-drawn 2D + limited procedural motion | Strong authorship, simple exports, good learning path | Drawing throughput is the bottleneck | Recommended foundation |
| Human drawing + controlled generative edits | Fast localized exploration and repetitive variants | Cleanup, consistency and licensing need measurement | Recommended optional accelerator |
| 2.5D: Blender blockouts + paintover | Reusable pose, perspective, lighting and camera | Need basic 3D skills and clean paintover | Weapons, environments, difficult poses |
| Skeletal 2D / Spine | Reusable character motion and costume structure | Rig preparation plus runtime/editor licensing | After static art is stable [S30] |
| Live2D portraits | Expressive anime faces with limited full-body animation | Layer preparation, rigging, SDK licensing/integration | One or two showcase portraits first [S31] |
| Full 3D cel-shaded cast | Reusable animation and costumes | Modeling, topology, rigging, materials, camera, lighting | Only with a capable dedicated 3D artist |

Spine and Live2D are not simply “free runtime libraries.” Review the applicable editor and publication terms and prove the intended engine integration before committing. [S30–S31]

**A minimal production asset inventory**

Three character master portraits with expressions; roughly 120–150 card images with planned motif reuse; 30–36 enemies/bosses using limited movement; three environment sets; 45–60 relic icons; UI frames/status icons; 10–20 short reusable VFX; a small music set and licensed/commissioned sound effects. Some events can use reusable location or character art rather than bespoke illustrations.

For the first demo, finish one representative character, 12 representative card images, one background, one enemy family, one costume variant and the full card/UI template before scaling. Test the most difficult asset types, not just easy icons.

Illustrative throughput arithmetic: 140 card images at 4–8 approved hours each is 560–1,120 hours, before portraits, UI, enemies or marketing. These are targets to validate, not rates expected from a returning beginner. At 20 production-art hours per week, cards alone would take 28–56 weeks. This is why a team artist or selective outsourcing is valuable.

**10. The artist-led AI workflow**

Your desired analogy to coding is sound: a good assistant should operate on the artist's editable project, follow constraints, propose inspectable changes, and let the artist revise or reject them. Merely offering more prompts or more random candidates does not provide that control.

There are **three distinct capabilities**:

1. A **language/vision assistant** interprets the brief, inspects context and proposes a plan.
2. A **document/scene tool bridge**, optionally using MCP, reads and edits layers, selections, objects, cameras and exports.
3. A **generation or image-editing backend** synthesizes pixels in a specified region under explicit conditioning.

MCP is the communication mechanism. It does not itself supply visual reasoning, dependable drawing skill, perfect identity preservation, segmentation, or production-ready topology.

**What exists, and what needs engineering**

| Component | Verified capability | Assessment for this project |
|---|---|---|
| Krita | Layered painting workflow; Python plugin API [S27] | Core editable source environment |
| Acly Krita AI Diffusion | Selection-based edits, control inputs, reference/region guidance and ComfyUI backend [S28] | First candidate for a practical assisted painting workflow |
| Community Krita MCP | Document/layer inspection, drawing primitives, filters, image readback and arbitrary Python [S29] | Prototype candidate; do not assume an official or hardened integration |
| Community MCP for Blender | Scene automation through a third-party bridge; Python execution [S32] | Useful for blockouts/cameras, with limited permissions |
| Custom narrow bridge | Asset-specific commands, constraints, validation and provenance | Proposed integration work; build only what repeated tasks justify |

No hands-on quality or security audit of these repositories was performed for this plan. Pin known versions, test on copies, and keep a normal manual workflow available when a plugin breaks.

**Recommended end-to-end asset process**

| Stage | Artist owns | Assistant can do | Approval artifact |
|---|---|---|---|
| Brief | Intent, character identity, mood, gameplay readability | Convert brief into a checklist and collect approved references | Short asset ticket |
| Thumbnails | Composition and silhouette exploration | Offer a small bounded set of alternatives or critique | Three small compositions |
| Construction | Gesture, perspective, anatomy, key props | Set up a Blender mannequin, camera and lighting | Saved scene plus guides |
| Linework | Final contours and visual hierarchy | Clean a specified region only, if helpful | Separate suggested layer |
| Flats/masks | Material assignment and palette | Fill named regions, create masks, check palette drift | Layer/mask preview |
| Rendering | Light logic, focal emphasis, material choices | Local shading/material candidates under locked line/pose guides | Before/after and difference image |
| Cleanup | Anatomy, expressions, hands, continuity | Flag likely inconsistencies; apply bounded edits | Reviewed layered source |
| Animation | Timing and expression intent | Prepare layer exports, repetitive keyframes, preview sheets | In-engine loop |
| Integration | Final acceptance | Resize, pack, validate metadata, import and render previews | In-game asset with provenance |

Spend most generative time on **an already constructed image**, not replacing the entire composition after every correction. Freeze identity anchors: facial proportions, hairstyle silhouette, costume seams, colors, prop dimensions and emblem placement. Use masks to preserve them.

A low denoise strength is not an absolute identity guarantee. Locking protected pixels during final compositing is more reliable than hoping a prompt will preserve them. Generative output should become a new candidate layer/group, never an irreversible flatten of the source.

**Concrete example: a costume-color variation**

The artist selects only the coat, labels face/hair/weapon as protected, and requests a different fabric treatment within the established palette. The assistant inspects the document and proposes two candidates using the fixed pose/line guide. Output is imported to a proposal group, clipped to the coat mask. The artist can toggle, erase, repaint and adjust opacity, then approve export.

If the desired change is just a color swap, use selections, adjustment/filter layers or deterministic pixel operations. Diffusion is unnecessary. Use generation when new material structure or folds are actually needed.

**Concrete example: a difficult attack pose**

The artist defines the action line and framing. Blender supplies a posed mannequin, prop position, camera, depth and lighting references. The artist draws the silhouette and face, then selectively uses an image model for fabric or rendering alternatives. The artist corrects anatomy and finishes the pose. Keep the .blend source so future costumes reuse the camera/pose; avoid separately generating each frame and expecting temporal consistency.

**A proposed MCP contract—not a list of existing plugin methods**

Expose a small API such as:

- Inspect document and get a downscaled preview.
- Create a proposal group and duplicate named layers.
- Read/set a selection mask and export approved control passes.
- Submit a job to a pinned generation workflow with model/seed/budget.
- Import a candidate as a new layer with metadata.
- Compare against protected regions and check export constraints.
- Export a preview, then publish approved assets through a separate command.

Keep destructive merge, flatten, overwrite, broad file access and arbitrary Python unavailable by default. Existing community bridges expose powerful operations; a production wrapper should narrow that surface. The Blender bridge explicitly documents arbitrary-code risks, and a 2026 GitHub advisory documents an affected download handler. Check the exact pinned revision and patches rather than treating a project name as safe or unsafe forever. [S32–S33]

**Implementation details worth getting right**

Serialize mutations through the application's supported GUI thread. Each operation should reference a document ID plus version/checksum, stable layer IDs and an explicit selection. If the artist edits the source while a job is running, mark the result stale and ask for a new comparison; never paste it into a changed document automatically. Record random seed, model hash, workflow version, dimensions and color profile. Seeds alone do not guarantee reproducibility across hardware or software updates.

Use localhost/authenticated bridges, allowlisted working directories and pinned dependencies. Do not expose raw tool ports publicly. Remote compute can receive only the approved image crops/masks, with explicit handling of private and adult source material. An LLM reviewing a picture is not a substitute for the artist's judgment.

**Four delegation levels**

| Level | Example | Artist involvement |
|---|---|---|
| Advisory | Explain cel shading or critique value grouping | Artist makes all changes |
| Assisted | Set up masks/layers or make a selected edit | Artist reviews each change |
| Bounded task | Produce two costume candidates from a locked master | Artist approves the plan and final result |
| Batch automation | Export all approved cards at required resolutions | Automated checks; inspect exceptions |

The most dependable fully automated work is deterministic: naming, resizing, atlas generation, file conversion, metadata, build validation and contact-sheet export. Generative tasks can run unattended to produce candidates, but final aesthetic approval remains a human task.

**11. Model selection, compute, rights and reproducibility**

| Route | Candidate | Why test it | Limitations |
|---|---|---|---|
| Local controlled diffusion | SDXL-compatible workflow and audited compatible checkpoints/controls | Established control ecosystem; reasonable first benchmark | Base license, fine-tune license and training provenance differ [S34] |
| Local instruction editing | The specific Qwen-Image-Edit release whose model card lists Apache 2.0 | Semantic image edits under a fixed reference | Benchmark hardware and integration; other Qwen releases may have different terms [S35] |
| Hosted image editing | Provider with suitable commercial terms and privacy options | Avoids local hardware setup; useful occasional complex edits | Ongoing cost, limits and content restrictions |
| Restricted/open-weight models | A specific FLUX variant, if its exact terms fit | Another candidate for a task-specific comparison | “Open weights” is not blanket commercial permission; model and output rights differ [S36] |
| Fine-tuning/LoRA | Consented original character/style material | Repeated identity/style tasks after the art bible stabilizes | Adds dataset, training, validation and versioning work |

Do not choose a model because a community label says “uncensored,” “commercial,” or “anime.” Archive the exact licenses and restrictions of weights, LoRAs, control models, plugins and any hosted service. A permissive base-model license does not clear third-party character likenesses, training examples, or downloaded fine-tunes.

For adult assets, use only tools and services that permit the actual intended content and business use. Where a provider does not permit it, use manual art or a separately licensed permitted workflow. Do not design production around bypassing restrictions. No live adult generation is proposed.

Begin with existing hardware. Run a fixed set of 20 jobs and measure VRAM, wall time, accepted candidates and cleanup. One GPU running a game editor and a diffusion backend can contend for memory. Two GPUs do not automatically combine memory for a single model. Queue work or assign separate jobs explicitly; buy hardware only after measuring the bottleneck.

**Acceptance benchmark for tools:** 20 representative tasks: faces at several angles, hands/props, costume edits, expressions, icons, line cleanup and backgrounds. Compare manual and assisted workflows at the same final standard, with order varied to reduce practice effects. Measure total artist time, rejected results, identity errors, editability and review time. A model that renders beautifully but doubles cleanup should not become the default.

**Build-vs-buy gate:** cap the first MCP/tool integration at roughly 40 hours. If it saves 10 minutes on 300 remaining assets, gross savings are 50 hours—only 10 hours before maintenance. It is a marginal productivity investment, though it may still have deliberate learning value. Track learning value separately instead of calling it a production saving.

Maintain an asset manifest: asset ID, source file, author, source/reference rights, permitted uses, AI involvement, model/version/hash, workflow, relevant prompt/seed, human edits, approval, content tier and export hash. Maintain one licensed clean example of every major workflow. Retain layered files and process evidence.

The US Copyright Office's 2025 report distinguishes protectable human authorship from purely generated material; creative selection, arrangement and modification may matter. That is US guidance, not a guarantee of EU ownership or a universal percentage test. [S39] For a Portugal/EU-based business, have counsel assess applicable IP, consumer, privacy and adult-content obligations. Article 50 AI Act duties depend on the system and content; do not assume every fictional anime illustration is a deepfake, or that fictional works have a blanket exemption. [S40]

**12. A six-month art-learning curriculum**

Plan **6–8 hours per week**, roughly 156–208 hours over 26 weeks. That is enough for meaningful foundations and a consistent limited style; it is not a promise of professional mastery. Work with one primary drawing course and one software manual instead of collecting courses.

| Weeks | Core skill | Game-related assignment | Permitted AI role |
|---|---|---|---|
| 1–4 | Tablet control, lines, simple forms, value, Krita layers/selections | 20 readable item silhouettes and 8 simple icons | Explain tools; critique after the drawing |
| 5–8 | Gesture, mannequin anatomy, heads in perspective | One adult character head sheet and six expressions | Pose/reference support; annotated critique |
| 9–12 | Anime stylization, hair masses, clothing construction | Character front/side/three-quarter sheet | Alternatives after your own design exists |
| 13–16 | Cel shading, palettes, materials, edge control | Six cards sharing one lighting/palette system | Masked rendering suggestions |
| 17–20 | Composition, perspective, Blender blockouts | One background plus a difficult character pose | Scene setup, camera/light experiments |
| 21–24 | Production consistency and simple animation | Twelve related cards; breathing/blink loop | Repetitive setup, exports and bounded edits |
| 25–26 | Portfolio review and workflow evaluation | Revisit your first character without generation | Compare progress; identify the next skill gap |

Recommended starting sources: Krita's Getting Started/manual for software [S41]; Proko Drawing Basics for structured foundations [S42]; Drawabox's introductory material for spatial construction and balancing practice with drawing for yourself [S43]. Add an anime-specific instructor only after comparing their teaching style and exercises; choose construction and feedback over imitation of a polished finish.

**Weekly pattern:** three short fundamentals sessions, two longer game-asset sessions, and one critique/redraw session. Keep at least one-third of drawing time free of pixel generation. Draw first, inspect/reference second, revise third. Repeat a monthly “same brief, no generation” piece to measure skill independently of model quality.

AI critique can be wrong. Ask for observable claims (“the near eye and far eye sit on inconsistent perspective axes”), then verify with references or a human mentor. Do not outsource taste development to an aesthetic score. A paid monthly critique from an experienced anime artist is likely more useful than another large model subscription.

**13. AI-assisted programming workflow**

You already have programming experience; preserve your role as architect and reviewer. Claude Code is one documented terminal/IDE agent option with file editing, command execution and MCP integration. Choose one primary coding assistant and evaluate alternatives on actual repository tasks rather than subscribing to several at once. [S44]

| Work | Delegation level | Required evidence |
|---|---|---|
| Content validators, export scripts, editor utilities | High | Example fixtures, repeatable outputs, useful errors |
| UI scaffolding and data adapters | Medium–high | Screen captures and hands-on interaction review |
| Combat primitives and save migrations | Bounded | Human-defined behavior, replay/invariant tests |
| Architecture, game feel, balance decisions | Human-led | Design rationale plus playtest evidence |
| Asset rights and store declarations | Human-owned | Provenance and actual policy review |

For each task, specify goal, affected modules, invariants, examples, failure modes, exclusions and acceptance criteria. Let the agent implement in an isolated branch/worktree and provide a short diff summary. Review code and play the changed behavior. Treat generated tests as another artifact to review; tests that repeat a flawed implementation do not establish correctness.

Useful regression cases include reshuffle ordering, exhausted cards, simultaneous death, nested triggers, action cancellation, save/load mid-run, unknown content IDs and edition-specific cosmetic fallback. Fuzz bounded event chains and log the smallest reproducing seed/action trace.

Keep release signing, publication, purchases and production credentials outside routine coding-agent access. That is particularly relevant when the same assistant can also run arbitrary Python through art plugins.

Do not budget an assumed “3× productivity” gain. METR's early-2025 randomized study found a 19% slowdown for experienced contributors on familiar repositories. Its February 2026 follow-up described measurement/selection problems and uncertain speedup estimates. Neither result determines your outcome; measure cycle time including review and rework on your project. [S45–S46]

**14. Team structure, schedule and milestones**

| Team | Division of work | Calendar envelope to 1.0 | Planning budget envelope |
|---|---|---|---|
| Solo + limited contractors | You own engineering/design; outsource art direction/key pieces/audio; smaller scope | 18–30 months for a reduced game | €60k–€100k including modest owner runway |
| Two people — preferred | You: game systems/tooling/design; partner: art/UI/animation; shared production | 15–24 months | €120k–€180k |
| Three people | Add designer/producer/QA/community or technical artist based on bottleneck | 12–20 months | €180k–€280k |

These are planning envelopes using modest founder draws, not Portuguese salary surveys or contractor quotes. Full market salaries, employer costs, VAT treatment, benefits and extensive outsourcing can materially exceed them. A solo learning-first version with a very small scope can cost less in cash but still consume substantial unpaid labor.

A three-person team does not automatically finish three times faster. Hiring a second programmer will not solve a portrait, UI or marketing bottleneck. Give one person final authority for combat design, one for art direction, and one for release decisions; the same person may hold multiple roles.

**Two-person baseline roadmap**

| Period | Deliverable | Evidence required before expanding spend |
|---|---|---|
| Weeks 1–2 | Product brief, content tiers, comparable cohort, two concept sketches | Clear buyer promise and feasible distribution route |
| Weeks 3–6 | Two small greybox experiments; one selected | External players understand and voluntarily replay |
| Weeks 7–12 | Vertical slice, engine exports, representative art batch | Fun loop plus sustainable asset throughput |
| Months 4–6 | Public-quality demo, store assets, save system, telemetry | Qualified traffic, usable onboarding, acceptable stability |
| Months 7–10 | Content expansion and closed balancing | Diversity of working decks; no major scope/throughput failure |
| Months 11–14 | Optional Early Access, if useful and independently funded | Paid build worth its current price; capacity for support |
| Months 15–18 | 1.0 polish, localization, accessibility and launch | Release checklist complete; remaining support reserve |
| Months 19–24 | Maintenance, selected DLC/port work | Incremental project economics justify it |

A start in late 2026 implies a nominal two-person 1.0 in early-to-mid 2028; keep a slip allowance rather than announcing that date now. The broader 15–24 month range includes variance. Add a support reserve to cash planning. A 10-hour/week solo project should sharply reduce scope; it cannot credibly reuse this full-time calendar.

Steam Early Access is a feedback/release approach, not a rescue financing assumption. Valve specifically advises against depending on a required number of sales to finish. [S47] A complete conventional launch may be preferable if your audience expects a finished narrative or you cannot sustain public update pressure.

**Definition of done for a vertical slice**

A stranger installs the game, learns the mechanic, plays a short run, loses or wins clearly, starts again, suspends/resumes, adjusts settings and understands the next meaningful choice. The slice includes final-quality representative art, sound and UI, an actual packaged build and an estimated remaining content cost. A technically impressive battle sandbox alone is not enough.


**15. Business model, budgets and sales scenarios**

Test a desktop base price in the **€14.99–€24.99** range, with **€19.99** as the model baseline. This is a proposed positioning range, not a claim about the market median. Select final pricing after the demo establishes scope, quality and comparable value.

Sell a complete gameplay experience. Cosmetic packs should have fixed contents and prices; avoid paid randomized packs or progression advantages. A later expansion can fund genuinely new mechanics/content. Do not count speculative cosmetics, mobile, subscription-platform deals or tool sales as money available to finish the base game.

**Illustrative €120,000 two-person budget**

| Cost category | Assumption | Amount |
|---|---|---:|
| Founder/team runway | 2 people × 18 months × €2,250/month allocation | €81,000 |
| Specialist art/audio and occasional critique | Scoped contracts | €10,000 |
| Software, AI compute, hardware allowance | Use existing equipment where possible | €3,000 |
| QA, localization and accessibility help | Initial selected languages/device coverage | €4,000 |
| Marketing assets, business/accounting/legal administration | Modest launch | €7,000 |
| Shared contingency/support reserve | Delay, fixes and early maintenance | €15,000 |
| **Total** | | **€120,000** |

The €2,250 allocation is a deliberately lean studio cash assumption, not take-home pay or a fully loaded market salary. Obtain local accounting/payroll estimates before treating it as sufficient. The reserve is shared, so a delay spends money otherwise available for postlaunch support. €150k–€180k can provide a healthier envelope; do not invent guaranteed funding to fill the gap.

**Auditable unit model**

Let list price P = €19.99, average realized price factor d = 0.75, illustrative effective consumer-tax factor v = 0.15, refunds/chargebacks r = 0.08, and store share s = 0.30.

Net receipts per initial sale = P × d ÷ (1 + v) × (1 − r) × (1 − s)
= €19.99 × 0.75 ÷ 1.15 × 0.92 × 0.70
= **€8.3958**, approximately **€8.40**.

The 15% factor is an artificial blended modeling input, **not Portugal's VAT rate or tax advice**. Real territories, platform tax handling, regional prices, refunds and contracts require a country-level model. The 30% share is a scenario assumption; platforms and agreements vary. No FX conversion is assumed.

| Initial paid copies, illustrative first 12 months | Modeled net receipts | Outcome against €120k cost |
|---:|---:|---:|
| 1,000 | €8,396 | Large shortfall |
| 5,000 | €41,979 | Does not fund the baseline team |
| 15,000 | €125,937 | Roughly recovers modeled cost; little margin |
| 40,000 | €335,832 | Supports further work if costs remain controlled |
| 100,000 | €839,580 | Breakout case; not the forecast |

These are scenarios, not probabilities or a point prediction. Zero/near-zero commercial return remains possible. Receipts are before publisher participation, any engine royalty, profit taxes and spending not included in the project budget.

| Recoverable project cost | Break-even copies at modeled €8.3958 |
|---:|---:|
| €35,000 lean cash spend, excluding substantial unpaid labor/living costs | 4,169 |
| €120,000 baseline | 14,293 |
| €240,000 larger scope/team | 28,586 |

A publisher taking 30% of these receipts after applicable recoupment would leave about €5.88 per unit at that stage, implying roughly 20,400 copies to return €120k to the studio under this simplified calculation. Actual advances and recoup waterfalls change timing and who bears which costs; model the contract rather than adding an advance twice.

Sensitivity: at €6 net per copy the €120k threshold is 20,000 copies; at €11 it is about 10,910. A fixed cost ceiling and a strong demo matter more than small software subscription savings.

**Cosmetics economics**

For a €5.99 pack, an illustrative 0.8 realized-price factor with the same tax/refund/store factors yields about €2.68 per purchased pack. With 15,000 base-game customers:

| Hypothetical attachment | Pack buyers | Incremental modeled receipts |
|---:|---:|---:|
| 10% | 1,500 | €4,025 |
| 25% | 3,750 | €10,063 |

These are not observed attachment rates. If the pack needs €8,000 of art, QA, storefront and support work, the lower case loses money and the upper case leaves little margin. Adult content should have its own incremental budget and demand test; it is not a dependable solution to weak base-game sales.

**Mobile economics**

At an assumed €4 net per mobile sale and €25k all-in port/launch cost, break-even is 6,250 copies. At €2.50 net it becomes 10,000. Include ongoing device/OS maintenance and opportunity cost. Do not apply mobile-industry average ad acquisition costs to this premium game: first demonstrate an audience or negotiate a credible porting/publishing offer.

**Funding avenues**

| Avenue | Appropriate stage | Key trade-off |
|---|---|---|
| Part-time self-funding/consulting | Prototype and learning | Lower cash exposure, longer calendar |
| Full-time bootstrapping | Only with a firm runway/cost cap | Maximum control and personal financial exposure |
| Publisher advance | After a convincing vertical slice | Funding/distribution in exchange for rights/share and contractual obligations |
| Crowdfunding | After an audience and concrete demo exist | Campaign/fulfillment workload; policy and payment dependence |
| Creator membership/support | When people already want continuing updates | Recurring obligations can divert development into content production |
| Grants/incubation | Only after eligibility and call rules are verified | Uncertain timing, reporting, match funding or track record requirements |
| Tooling revenue | After a proven internal tool attracts outside demand | Separate product/support business |

Kickstarter's current rules require transparent AI use and prohibit pornography; payment-partner rules also apply. It is not a default funding route for an explicit adult edition. [S50] No specific open Portuguese/EU grant or Patreon eligibility is assumed in the financial plan.

A publisher pitch should include a playable build, the hook, target audience, comparable analysis, team responsibilities, monthly burn, production evidence, requested funding, distribution/content plan and documented AI/asset rights. Evaluate territory/platform rights, term/reversion, recoupable marketing caps, approval rights, localization ownership, source delivery, audit rights and treatment of adult content/AI. Compare offers by cash flow and service commitments, not just headline revenue split.

**16. Marketing, localization and audience development**

Use two audience-facing streams if needed: a clean gameplay channel suitable for general discovery and a clearly age-gated adult-content channel where allowed. Both should accurately describe the product. Do not rely on creators knowing which content is safe to show; supply clean builds, clean thumbnails and explicit content notes.

**Positioning sentence to test:** “An anime roguelike deckbuilder where every card changes with your stance, turning a single hand into two competing plans.” The mechanic is the first sentence; character art makes that promise appealing.

| Stage | Work | Metric that matters |
|---|---|---|
| Concept | Short mock combat clips and two capsule concepts | Can target players explain the hook? |
| Slice | Publish a truthful store page when visuals represent the intended game | Qualified visits and wishlist adds by source |
| Demo | Reach genre creators and relevant communities; improve first run | Tutorial completion, voluntary replay, return play |
| Prelaunch | Focused demo event, localized store assets, press kit | Cohort quality and trend, not just a big total |
| Launch | Reliable build, clear known issues, rapid critical fixes | Sales, refunds, crash/support rates, reviews |
| Postlaunch | Measured patches and small content beats | Returning players and economical incremental sales |

Steam Next Fest currently allows one participation per title and requires an unreleased base game plus a playable demo. Choose a strong demo milestone, not the earliest available date; enter before Early Access release. Verify the specific edition's deadlines. [S48]

Use Steam's UTM analytics for external campaigns while respecting its attribution limits. [S49] Track source, visits, wishlist additions and demo engagement. A larger low-intent adult-art following may convert worse to a strategy game than a smaller deckbuilder audience.

There is no universal “enough wishlists” threshold. As an arithmetic stress test, 20,000 wishlists × 10% first-week conversion = 2,000 purchases, about €16.8k modeled receipts. That is neither a lifetime-sales forecast nor enough to recover €120k. Vary conversion, wishlist age, regions and organic discovery; update with actual cohort data.

**Low-budget marketing allocation:** prioritize a professional capsule/key visual, a gameplay-focused trailer, excellent demo onboarding, a press kit and time for targeted outreach. Run only small advertising tests until you can estimate incremental purchase value. Track cost per qualified visitor/wishlist, not views alone. Stop a campaign if realistic downstream revenue cannot cover acquisition costs.

Potential language order: English at launch; then choose Simplified Chinese, Japanese, Korean, Portuguese and others using demo/wishlist evidence and localization quotes. Anime comparables support investigating East Asian audiences, but not assuming automatic localization ROI. Translate mechanics, store copy and tutorial text with human review; LLM drafts require a glossary, placeholders checks and in-context QA. Global Steam language support is not equivalent to a separate mainland-China publishing approval.

Disclose AI-assisted shipped content accurately on the relevant store forms. A process post showing sketches, masks, edits and approved results can demonstrate authorship and craft, but do not claim “hand-drawn” where that would mislead buyers. Give collaborators a clear AI policy before hiring.

Steam's current survey focuses on AI-assisted content shipped to and consumed by players, such as artwork, narrative, audio and localization; routine development-tool efficiency is not its focus. Human editing does not automatically make generated artwork outside that disclosure scope. Follow the current questionnaire for your actual workflow. [S14]

**17. Decision gates and a compact risk register**

The following thresholds are **internal starting hypotheses**, not published industry benchmarks. Track denominators, recruitment source and repeat testers; small samples provide direction, not statistical proof.

| Gate | Initial target/evidence | If it fails |
|---|---|---|
| Concept, week 6 | At least 20 relevant external testers; a majority can describe the hook unaided; at least 12 voluntarily start another run | Iterate core loop before new content |
| Art pipeline, week 10–12 | Representative batch meets style/readability standard at a measured affordable rate | Simplify style, reduce count or bring in artist help |
| Distribution, before adult asset batch | Representative content and AI workflow accepted/clarified through relevant routes | Pause that edition's spend; continue viable clean core |
| Demo, month 6 | Initial target ≥75% tutorial completion and ≥25% voluntary return within 7 days among a meaningful observable cohort | Diagnose recruitment/onboarding/value before interpreting failure |
| Production, quarterly | Remaining backlog fits measured throughput plus buffer | Cut content or extend only with secured runway |
| Release readiness | No known critical save-loss issues; stable target builds; support reserve | Delay feature additions, fix reliability |
| Mobile | Conservative contribution can cover port, QA, maintenance and opportunity cost | Do not port yet |
| Tool spinoff | Repeated unsolicited demand plus willingness to pay/supportable scope | Keep it internal |

Choose the demo's sample target before launching; around 100+ external players is more informative than 10 friends, but metrics are still noisy. Ask return-play permission appropriately and avoid collecting adult-content preferences or unnecessary identifiers in telemetry. Aggregate gameplay data is usually enough for balancing.

| Risk | Concrete signal | Mitigation/decision |
|---|---|---|
| Mechanically generic game | Players describe only the art, not a combat difference | Refine one visible mechanic |
| Art scope exceeds capacity | Approved hours per asset exceed budget | Fewer characters; simplify; outsource anchors |
| AI drifts from art bible | Faces/props need repeated repainting | Stronger references/masks or manual work |
| Tool-building becomes the project | Weeks pass without better playable builds | Enforce 40-hour initial cap and measured ROI |
| Adult platform/payment loss | Rejections or changed terms | Independent clean package and revenue assumptions |
| Poor discoverability | Good playtests, little qualified traffic | Improve positioning/creative assets and outreach |
| Engine/mobile mismatch | Export or lifecycle failures in spike | Resolve before engine/content commitment |
| ML optimizes a bad proxy | Bot metrics improve but human fun declines | Human playtests and multi-policy evaluation |
| Burnout | Learning and production consume all spare time | Protected weekly schedule and smaller scope |
| Cash shortfall | Remaining runway less than completion plus support | Cut scope, seek funding, or pause before obligations grow |

**18. First 90 days: an executable work program**

| Weeks | Engineering/design | Art/AI learning | Commercial work | Output |
|---|---|---|---|---|
| 1–2 | One-page rules; paper/greybox battle | Tablet/Krita basics; 10 silhouettes | Compare 30 titles; define adult tier; feasibility inquiries | Decision brief |
| 3–4 | Prototype stance mechanic | One head construction sheet | Observe first testers | Playable loop A |
| 5–6 | Prototype alternative; choose; export spike | Palette/line rules; mentor critique | Test the hook with ≥20 relevant people | One selected concept/engine |
| 7–8 | Save/replay; content schema; random-agent tests | Master character; first six card images | Gather scoped contractor quotes | Production skeleton |
| 9–10 | Intent UI, sound/VFX integration | Controlled-edit benchmark; minimal bridge if justified | Validate proposed content routes | Representative asset batch |
| 11–12 | Short complete run; stable packaged build | Finish demo template assets | Capture trailer material; refresh cost estimate | Vertical slice and go/no-go |
| 13 | Fix highest-impact issues; plan next quarter | Redraw an early piece without generation | Decide funding and scope | Fund, shrink or stop decision |

Your weekly allocation as the technical founder could be 22 hours engineering/design, 8 hours art study/production, 6 hours testing/analysis and 4 hours commercial/coordination. That is a trade-off, not a 40-hour programming week plus art at night. With an artist partner, use their critique to improve your skills while they retain responsibility for production consistency.

By day 90, you should have evidence for five questions: Is the game fun? Can the team make its art? Is its content distributable? Is the remaining scope affordable? Does using AI actually improve approved-output throughput?

**19. A later service/tool avenue using your expertise**

The most credible adjacent product is a small **artist-controlled asset assistant** developed from actual game-production pain. A first version might organize documents, preserve locked regions, record provenance, batch exports and preview in-engine assets. Another candidate is a deterministic deckbuilder simulation/QA toolkit.

Treat either as a separate option after the internal tool proves useful:

- Open-source a narrow bridge to improve reliability and reputation, if its licensing and maintenance burden make sense.
- Sell a supported workflow or integration to small studios only after several external teams reproduce its value.
- Offer a scoped consulting service around balance simulation or pipeline automation before building a hosted SaaS product.
- Keep public adult-content hosting/generation out of the initial tooling business; it changes the operational and payment requirements substantially.
- Do not combine the game and tool revenue forecasts. One customer base has not validated the other.

A useful R&D metric is “artist minutes to an accepted, editable asset matching a supplied design,” with consistency and human control constraints. That is closer to your goal than prompt win rates or generic image-preference scores.

**20. Recommended commitment**

Fund a **12-week discovery/vertical-slice phase**, then make the larger production decision. Pursue avenue B if the adult content route is verified and its incremental demand is real. Keep A as the viable clean product foundation, and use C only if research shows adult presentation is central to why people buy.

For the first implementation: Godot/GDScript; one stance-based protagonist; deterministic simulation; Python analysis against the same engine; Krita source art; optional controlled diffusion; Blender reference scenes; a minimal MCP bridge; premium Steam-first distribution. Allocate art learning explicitly. Keep the full project small enough that human taste, playtesting and final review remain affordable.

**21. Source register and verification notes**

All links were researched for this report on 10 October 2026. Dynamic pages can change. Sources support the nearby factual statements; original design proposals, schedules, budgets and scenario arithmetic are the author's planning recommendations.

| ID | Source | Use and limitation |
|---|---|---|
| S1 | [Newzoo: Global games revenue cracked $200 billion in 2025](https://newzoo.com/articles/global-games-market-2025) | June 18, 2026 revised estimates and 2028 forecast |
| S2 | [Newzoo: September 2025 market outlook](https://newzoo.com/articles/global-games-market-189-billion-2025/) | Older forecast vintage, explicitly distinguished |
| S3 | [SteamDB: annual releases](https://steamdb.info/stats/releases/) | Dynamic catalog counts; not sales |
| S4 | [SteamDB: roguelike-deckbuilder releases](https://steamdb.info/stats/releases/?tagid=1091588) | Dynamic tag-based counts; historical retagging possible |
| S5 | [VGI: Global Indie Games Market Report 2024](https://app.sensortower.com/vgi/assets/reports/VGI_Global_Indie_Games_Market_Report_2024.pdf) | Estimates; broad indie definition; selection limitations |
| S6 | [Playstack: Balatro over 5 million copies](https://www.playstack.com/news/balatro-5-million-copies-sold/) | Publisher milestone, not typical performance |
| S7 | [Mega Crit: March 2026 Neowsletter](https://www.megacrit.com/news/2026-3-13-neowsletter-issue-20/) | Developer's first-week sales announcement |
| S8 | [Slay the Spire 2 on Steam](https://store.steampowered.com/app/2868840/Slay_the_Spire_2/) | Current competitive product and Early Access |
| S9 | [Monster Train 2 on Steam](https://store.steampowered.com/app/2742830/Monster_Train_2/) | Competitive product reference |
| S10 | [Chrono Ark on Steam](https://store.steampowered.com/app/1188930/Chrono_Ark/) | Features, cosmetics, dates, language-specific review snapshot |
| S11 | [NEOVERSE on Steam](https://store.steampowered.com/app/994220/NEOVERSE/) | Character presentation, costume packs, review snapshot |
| S12 | [GDC: 2026 State of the Game Industry findings](https://gdconf.com/article/gdc-2026-state-of-the-game-industry-reveals-impact-of-layoffs-generative-ai-and-more/) | Professional survey, not a player-demand survey |
| S13 | [Steamworks: onboarding](https://partner.steamgames.com/doc/gettingstarted/onboarding) | Fee and content/payment-partner restrictions |
| S14 | [Steamworks: content survey](https://partner.steamgames.com/doc/gettingstarted/contentsurvey) | Mature-content and generative-AI disclosure |
| S15 | [itch.io: NSFW update](https://itch.io/updates/update-on-nsfw-content) and [free adult reindexing update](https://itch.io/t/5149036/reindexing-adult-nsfw-content) | Historical official policy events; paid current route must be confirmed |
| S16 | [Epic distribution](https://store.epicgames.com/distribution) and [content guidelines](https://legal.epicgames.com/epicgames/content-guidelines) | Current revenue-share offer; pornography restriction |
| S17 | [GOG developer quick start](https://docs.gog.com/quick-start/) | Onboarding route; no assumed acceptance |
| S18 | [Nutaku Publishing contact](https://nutakupublishing.com/contact/index.html) and [content compliance process](https://nutakudoc.atlassian.net/wiki/spaces/NPG/pages/4357619715/Content%2BCompliance%2BReview%2BProcess) | Pitch and review routes, not pre-approval |
| S19 | [DLsite circle AI-classification help](https://cs-circle.dlsite.com/hc/ja/articles/14941563173657) | Primary endpoint found but inaccessible; current rules remain unverified |
| S20 | [Apple App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) | Sexual-content and platform requirements |
| S21 | [Google Play: inappropriate content](https://support.google.com/googleplay/android-developer/answer/9878810) | Sexual-content restrictions |
| S22 | [Stripe: prohibited and restricted businesses](https://stripe.com/legal/restricted-businesses) | Adult-content/payment constraint |
| S23 | [Godot license](https://godotengine.org/license/) | MIT engine licensing |
| S24 | [Godot Android export](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_android.html), [iOS export](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_ios.html), [web export](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_web.html) | Current C# platform caveats |
| S25 | [Unity plans](https://unity.com/products) and [runtime-fee cancellation](https://unity.com/blog/terms-update-runtime-fee-cancellation) | Eligibility and cancellation; check exact current terms |
| S26 | [Unreal Engine licensing](https://www.unrealengine.com/license) | Standard royalty structure and exceptions |
| S27 | [Krita: Python plugin guide](https://docs.krita.org/en/user_manual/python_scripting/krita_python_plugin_howto.html) | Supported plugin approach |
| S28 | [Acly Krita AI Diffusion](https://github.com/Acly/krita-ai-diffusion) and [handbook](https://docs.interstice.cloud/) | Controlled-generation capabilities; not benchmarked here |
| S29 | [SanSaSane Krita MCP](https://github.com/SanSaSane/krita-mcp) | Community tool surface; not an official/hardened integration claim |
| S30 | [Spine runtime license](https://en.esotericsoftware.com/spine-runtimes-license) | Licensing dependence |
| S31 | [Live2D SDK release license](https://www.live2d.com/en/sdk/license/) | Publication terms and exceptions |
| S32 | [MCP for Blender](https://github.com/ahujasid/mcp-for-blender) | Third-party project and code-execution caveat |
| S33 | [GitHub advisory GHSA-5hr7-6m56-f3rg](https://github.com/advisories/GHSA-5hr7-6m56-f3rg) | Version-specific security finding; check current patches |
| S34 | [SDXL base model card](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0) | Model/license starting point; not blanket rights clearance |
| S35 | [Qwen-Image-Edit model card](https://huggingface.co/Qwen/Qwen-Image-Edit/blob/main/README.md) | Specific release and license; do not generalize to all variants |
| S36 | [FLUX.1-dev license](https://github.com/black-forest-labs/flux/blob/main/model_licenses/LICENSE-FLUX1-dev) | Model-use/output distinction; read exact version |
| S37 | [Google OR-Tools](https://developers.google.com/optimization) | Optimization toolkit |
| S38 | [Optuna](https://optuna.org/) | Hyperparameter/black-box optimization framework |
| S39 | [US Copyright Office: AI copyrightability report](https://www.copyright.gov/ai/Copyright-and-Artificial-Intelligence-Part-2-Copyrightability-Report.pdf) | US guidance; jurisdiction-limited |
| S40 | [European Commission: Article 50 transparency FAQ](https://digital-strategy.ec.europa.eu/en/faqs/transparency-obligations-under-article-50-ai-act) and [guidelines](https://digital-strategy.ec.europa.eu/en/policies/guidelines-ai-transparency-obligations) | Applicability depends on role/content |
| S41 | [Krita Getting Started](https://docs.krita.org/en/user_manual/getting_started.html) | Software learning |
| S42 | [Proko Drawing Basics](https://www.proko.com/course/drawing-basics) | Structured foundational curriculum; optional paid material |
| S43 | [Drawabox: the 50% rule](https://drawabox.com/lesson/0/2/50percent) | Educational reference; report's time allocation is its own proposal |
| S44 | [Claude Code overview](https://code.claude.com/docs/en/overview) | Coding-agent and MCP capabilities |
| S45 | [METR: early-2025 developer productivity study](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/) | Specific randomized study, not a universal AI result |
| S46 | [METR: February 2026 measurement update](https://metr.org/blog/2026-02-24-uplift-update/) | Follow-up uncertainty and selection issues |
| S47 | [Steamworks: Early Access](https://partner.steamgames.com/doc/store/earlyaccess) | Product/financing guidance |
| S48 | [Steamworks: Next Fest](https://partner.steamgames.com/doc/marketing/upcoming_events/nextfest) | Eligibility and one-participation rule |
| S49 | [Steamworks: UTM analytics](https://partner.steamgames.com/doc/marketing/utm_analytics) | Campaign attribution tooling |
| S50 | [Kickstarter rules](https://www.kickstarter.com/rules) | AI disclosure, mature content and payment-partner constraints |

**Research limitations.** This is a decision-oriented desk-research plan, not a sales forecast, hands-on tool benchmark, legal opinion or completed 30-game cohort study. Public evidence does not establish sales distributions for your exact niche or adult-cosmetic attachment. No distributor has reviewed your proposed assets, no quotes have been obtained, and the DLsite current-policy route remains unresolved. Those uncertainties are tied to early decision gates rather than hidden inside optimistic revenue estimates.




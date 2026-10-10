The plan is a working brief you can click through: [Anime deckbuilder field plan](http://127.0.0.1:43123). It compares five commercial avenues, four engines, the October 2026 market numbers, and an art practice where a model works inside drawings you can still correct.

**Start here.** Sell one premium, all-ages desktop game on Steam at about $18–$20. Build it in Godot 4 with a single C# rules assembly that both the game and a balance lab call. The hook is a deckbuilder whose encounters are designed like optimization problems, with a post-run ledger that shows one true counterfactual. Draw for months before an agent paints inside your lines. Ship one character. Port a SFW build to mobile after 1.0. If you still want adult costumes, ship them later as a separate build on a store whose payment processor allows them.

## What the market actually looks like

Savepoint counted every Steam game tagged “Roguelike Deckbuilder.” On 17 August 2026 that was 1,604 titles: 835 released and 769 announced. Releases went from 18 in 2019 to 253 in the first seven and a half months of 2026, about 403 annualized. The top 10 games hold 67% of 1,200,075 reviews. About 1 in 9 released games reach 1,000 reviews (roughly 30–50k units by the usual review multiplier). In October 2024 that rate was 1 in 6. The median paid title’s estimated lifetime gross fell from about $37,000 to about $19,200. Median launch price is $9.50, down from $17.99 in 2020.

The games people still talk about did not follow that price down. Balatro is $14.99, from one developer plus publisher Playstack (Playstack said more than 7 million units across platforms by October 2025; a Steam-only tracker on 10 October 2026 estimated about 4.5 million Steam copies and $40 million Steam gross, 98% positive). Slay the Spire’s own early milestone was 1.5 million copies by March 2019, after about 800 copies in the first three days, with roughly 30% of early sales from China. Mega Crit started as two people. Slay the Spire 2, per Alinea’s 9 July 2026 estimate, did about 7.1 million Steam copies and $141.7 million gross in four months of Early Access, and Savepoint still had it at 57% positive. Monster Train 2 did about 525,000 Steam copies and $10 million gross; its gameplay DLC attached above 21% at the peak, then daily players fell when Slay the Spire 2 launched.

Alinea put roguelike Steam gross near $400 million in 2025, up 80% on 2024, and approaching $500 million by mid-May 2026. Broader indie demand is also up: Mordor Intelligence puts a standalone indie market at about $5.54 billion in 2026 and $10.83 billion by 2031. Those are different baskets from your revenue. Budget a new studio against the “noticed” band, around a thousand reviews. Treat a Balatro outcome as luck plus an unusual verb.

The adult shelf is a different catalog. KinkyGames, on 10 October 2026, tracked 9,736 adult Steam games, 1,656 released in 2025, visual novel on 5,431 of them, median price $9.99. A deckbuilder that happens to be illustrated in an anime style is a different shelf from that pile.

## Five avenues

1. **SFW premium, Steam first.** The default. One purchase, a free demo, Next Fest, Simplified Chinese if the demo lands. Adult wardrobe stays out of the Steam depot until the SFW game stands up, and even then it is a separate build.
2. **Two catalogs from the first public build.** Same rules, two art sets, sold the day you go public. You split discovery, and a mixed message can tell the Slay the Spire audience the game is for someone else.
3. **Adult-first, mainstream later.** Patreon or a specialist store can fund a long production. Apple, Google Play, Epic, and consoles stay closed, and every one of these platforms changed its adult rules between 2024 and 2026 because of card networks.
4. **A publisher after the demo is fun.** The Balatro shape: you keep the design, someone else runs the launch. Sign after strangers already replay the demo.
5. **Mobile free-to-play first.** A poor fit. Explicit sexual content is not allowed on the Apple App Store or Google Play, and a gacha deckbuilder is a different game from the one you described.

Steam allows labeled, age-gated adult games and takes the usual 30% after a $100 app fee. Since July 2025 it also bars content that may violate payment-processor rules, and it will not ship live-generated adult sexual content. itch.io’s default share is 10%, with an explicit banned-theme list, and Stripe is suspended for 18+ payments. DLsite has been without Visa, Mastercard, and Amex since April 2024. Patreon’s March 2026 illustrated-content rule is worth adopting everywhere: characters must be unmistakably adults on the page, not merely declared adults in the lore. Card networks currently refuse sexual content involving anyone under 18 or drawn to read as under 18, non-consent, incest, and bestiality. That line gets games removed and processor accounts closed.

Keep one simulation and two exports. The Steam upload contains no adult files, because Steam asks you to disclose adult content that is in the build even when players cannot open it. The adult edition, if you make one, swaps portraits and outfits. It does not fork combat. This is a storefront reading as of early October 2026, not legal advice. Re-read the policy the month you open an account, and keep a mailing list you own.

## Stack, and where the math goes

Godot 4 with C# is the default. It is free, MIT, and royalty-free, and a `dotnet test` project can play a hundred thousand seeded fights with no window open. Python reads the logs. It does not get a second copy of the rules. Unity 6 is the alternative only if a SFW mobile port is a year-one requirement; re-read its license the week you start, because that license has moved before. A custom engine and GameMaker are the wrong production bet for a tools-heavy card game.

Day one, cards must be readable without hover, targets must be large enough for a thumb, and saves must be versioned. The mobile port will otherwise be a rewrite. iOS signing needs a Mac when you get there.

Use the optimization work in three player-facing places and a lab:

- A **seed auditor** rejects daily seeds whose solved difficulty, under a strong heuristic, falls outside a band you set.
- A **run ledger** offers one counterfactual after a loss, computed by a shallow search over your effect grammar, so it cannot invent a rule.
- **Sparring** lets a heuristic play your deck against a dummy. Campaign enemies stay hand-authored puzzles.
- In the lab: a power-budget solver inside designer templates, inclusion-effect regression from self-play, a search that flags unbounded combos, and offline encounter calibration inside a hand-authored pool.

Leave runtime card-text generation, runtime image generation, and an AI dungeon master out of the shipping game. Code assistants do not need a Steam AI disclosure under Valve’s 2026 wording. Generated art the player sees does.

## Drawing, with the agent in the junior seat

The useful analogy is how you already use a coding model.

| Level | Coding | Art |
| --- | --- | --- |
| 1 | Ask in the browser | You draw. The model critiques a photo against a rubric. |
| 2 | CLI boilerplate | A Krita or Blender MCP creates the file, guides, layers, mannequin, and camera. |
| 3 | Implement a pattern you designed | Your lines, flats, and masks drive a saved ComfyUI graph in Krita AI Diffusion. |
| 4 | Draft a feature, then edit it | A low-denoise paint-over lands on a new layer. You repaint anything you cannot defend. |

Months 1–3 are Krita only, five hours a week: construction, values, heads, hands, cloth. ControlNet cleanup of your own lines starts in months 4–6, after a one-page style bible. A LoRA waits until you have a few dozen images that already look like the same person drew them, trained only on those. Blender, through mcp-for-blender, is for posed mannequins and depth, line, and normal renders. Generated meshes are reference. krita-mcp then runs the saved graph into the open document so the result sits in your undo history. Another seed is not a correction.

Card art is a bust that reads at about 300 pixels: graphic silhouette, limited palette, hair as masses. Study Cobalt Core and Wildfrost for how little art a great deckbuilder needs, Chrono Ark for anime presentation in this genre, and Into the Breach for readability. Private master studies teach the eye and do not ship. Do not train on a living artist’s commercial work. Read the checkpoint license. Commission the capsule from a human if yours is not ready, and study it.

## Calendar and money

Solo, if the game stays one fighter: paper rules in six weeks, a headless sim, an ugly playable by month five, one finished character, a public demo around months 8–12, desktop 1.0 around months 18–24. Two people compress that by overlapping art and code. Three people should spend the third seat on playtests, audio, and the store. A second character is how the date slips.

Version one is roughly 70–90 cards, three acts, a dozen enemy types, a short relic list, and one boss you can explain out loud. The site’s money panel runs the arithmetic. At the noticed preset — 40,000 copies, $19.99, 60% of list price actually realized, Steam’s 30% — the base game nets about $336,000 before tax and contractors. The quiet preset, 2,000 copies, nets about $17,000, which matches the genre median. A cosmetic attach is a side line. Monster Train 2’s 21% was gameplay DLC. Wardrobe packs usually do worse, and an off-Steam adult pack reaches fewer buyers than the base game. Contract a composer, a capsule, and a human Simplified Chinese translation if those gate the store page. They are thousands of dollars, not a second salary.

The first month is smaller than the plan: one page of effect grammar, thirty paper cards a friend will replay, five hours of heads, an empty Godot .NET project with one seeded test, and a written sentence about who an adult edition would be for. Then ignore that edition until the paper game is fun.

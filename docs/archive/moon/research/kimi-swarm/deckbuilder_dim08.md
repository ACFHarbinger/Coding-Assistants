# Dimension 08 — Mathematical Optimization & Machine Learning as Features/Services for a Roguelike Deckbuilder

**Research date:** October 2026
**Scope:** How a 1–3 person team with math-optimization + ML expertise can turn those skills into a competitive advantage in a roguelike deckbuilder (Slay the Spire-like): automated balancing, PCGML, player modeling/DDA, AI autoplay testing, personalization features, practical indie-scale tooling, and an honest "where ML is NOT worth it" assessment.
**Method:** 24 independent English web searches (Oct 2026), covering academic literature (IEEE CoG/ToG, GECCO, AAAI AIIDE), practitioner tooling (Godot RL Agents, ONNX Runtime, GameAnalytics), and 2025–2026 industry sources (LLM NPC economics, StS2 telemetry ecosystem).

---

## 1. Automated Game Balancing (simulation, evolutionary search, MCTS)

### E1.1 — Multi-objective evolutionary balancing of card games is proven feasible
- **Claim:** Automatic balancing of card games via multi-objective evolutionary algorithms (optimizing fairness + excitement objectives such as win rate and average tricks) produces decks as good as or better than published commercial decks.
- **Source:** Volz, Rudolph & Naujoks, "Demonstrating the Feasibility of Automatic Game Balancing," GECCO 2016
- **URL:** https://dl.acm.org/doi/10.1145/2908812.2908913 ; preprint https://arxiv.org/html/1603.03795v1
- **Date:** 2016-03-11 (arXiv)
- **Verbatim excerpt:** "We apply a multi-objective evolutionary algorithm to obtain decks that optimise objectives developed to express the fairness and the excitement of a game of top trumps, e.g. win rate and average number of tricks… The possibility to generate decks better or at least as good as decks from published top trumps decks in terms of these objectives is demonstrated."
- **Context:** Foundational result. Note the multi-objective framing: balance is NOT a single scalar (win rate), it trades fairness against excitement — a lesson directly transferable to deckbuilder card/enemy tuning.
- **Confidence:** High (peer-reviewed, canonical citation).

### E1.2 — Evolutionary deckbuilding in Hearthstone (cards → decks → balance detection)
- **Claim:** Evolutionary algorithms can generate competitive Hearthstone decks, and the authors explicitly frame deck generation as a balance tool for developers ("adding new sets of cards may unbalance the game… new cards can affect previous rules, as well as all the possible combinations of card effects").
- **Source:** García-Sánchez, Tonda, Squillero, Mora, Merelo, "Evolutionary Deckbuilding in HearthStone," IEEE CIG 2016
- **URL:** https://jakubkowalski.tech/Projects/LOCM/literature/Garcia2016Evolutionary.pdf
- **Date:** September 2016
- **Verbatim excerpt:** "These techniques can also be interesting for CCGs manufacturers or developers, as adding new sets of cards may unbalance the game. Balancing games is a complex task, as new cards can affect previous rules, as well as all the possible combinations of card effects."
- **Context:** Uses the MetaStone simulator. Demonstrates the core loop a deckbuilder dev needs: fast headless simulator + evolutionary search over deck/card space + win-rate fitness.
- **Confidence:** High.

### E1.3 — Evolving Hearthstone agents and decks co-competitively
- **Claim:** Evolution can optimize not just decks but the *agents* playing them; coevolutionary competitive-collaborative setups (one population for agents, one for decks) are a proposed route to balancing.
- **Source:** "Optimizing Hearthstone Agents using an Evolutionary Algorithm," arXiv 2410.19681
- **URL:** https://arxiv.org/html/2410.19681v1
- **Date:** 2024-10-25
- **Verbatim excerpt:** "In future work, we can study the combination of collaborative-competitive coevolutionary methods to use different populations, each one aimed to a different objective: one to improve the parameters of the agent for a specific deck… and other devoted to generating the decks to play… in order to obtain agent/decks configurations that best suit the current state of the evolution."
- **Context:** Key design insight for a roguelike deckbuilder: you need *both* a competent autoplay agent AND a card/deck generator; evolving them against each other surfaces degenerate strategies (which is exactly what you want to find before players do).
- **Confidence:** High.

### E1.4 — Quality-Diversity (MAP-Elites) for diverse, high-quality content including Hearthstone decks
- **Claim:** MAP-Elites and its variants generate *diverse* good solutions in one run — applied to Hearthstone decks spanning playstyle niches, bullet-hell levels, Mario levels, and dungeon layouts. CMA-ME outperforms vanilla MAP-Elites on Hearthstone archives.
- **Source:** Gravina, Khalifa, Liapis, Togelius, Yannakakis, "Procedural Content Generation through Quality Diversity," IEEE CoG 2019; Fontaine et al., CMA-ME
- **URL:** https://quality-diversity.github.io/papers ; https://gameaibook.org/wp-content/uploads/2025/08/III.Generate.pdf
- **Date:** 2019 (CoG); book chapter 2025
- **Verbatim excerpt:** "Quality-diversity (QD) algorithms search for a set of good solutions which cover a space as defined by behavior metrics. This simultaneous focus on quality and diversity with explicit metrics sets QD algorithms apart from standard single- and multi-objective evolutionary algorithms… Creating multiple systematically varying solutions allows new approaches to creative human-AI interaction as well as adaptivity." / "A variant of MAP-Elites using sliding boundaries… was used… to evolve decks for Hearthstone."
- **Context:** For a deckbuilder, QD is arguably a better fit than single-optimum evolution: you want an *archive* of enemies/cards/relics that are each good but occupy different niches (aggressive/defensive/combo; high-skill/low-skill). Behavioral characteristics = design levers you control.
- **Confidence:** High.

### E1.5 — Balancing via PCG framed as an MDP; neural deep player behavior models (Ubisoft)
- **Claim:** Level/game balancing can be framed as a Markov decision process and solved with PCGRL-style agents; alternatively, neural "deep player behavior models" (Pfau et al., Ubisoft) trained on existing player data can estimate game balance without live playtests.
- **Source:** AAAI AIIDE paper "Game Balancing via Procedural Content Generation and [RL]" (related-work section)
- **URL:** https://ojs.aaai.org/index.php/AIIDE/article/download/36856/38994/40933
- **Date:** recent AIIDE (Pfau et al. 2020 referenced)
- **Verbatim excerpt:** "Pfau et al. (2020) introduce neural network-based deep player behavior models to replicate human in-game behavior based on existing player data in order to estimate game balance… In contrast to the existing works, we do not incorporate any gamespecific information and frame level balancing as a Markov decision process (MDP)."
- **Context:** Two distinct industry-relevant strategies: (a) surrogate player models trained on telemetry (needs data — post-launch), (b) search/RL balancing with no game-specific info (works pre-launch with a simulator).
- **Confidence:** High.

### E1.6 — Real-world evidence: Slay the Spire 2 runs telemetry-driven weekly balance
- **Claim:** Mega Crit's Slay the Spire 2 (Early Access, ~500K concurrent launch) embeds telemetry that reports per-run card usage, enemy damage, and map route timing, which "forms the basis for weekly balance updates."
- **Source:** Mixvale coverage of StS2 Early Access; corroborated by PC Gamer's report of Mega Crit's first balance pass ("these changes are 'the first of many'")
- **URL:** https://www.mixvale.com.br/2026/03/09/mega-crit-launches-slay-the-spire-2-early-access-with-new-co-op-mode-for-players-en/ ; https://www.pcgamer.com/games/card-games/mega-crit-responds-to-the-panic-over-slay-the-spire-2s-1st-balance-pass-saying-these-changes-are-the-first-of-many-no-change-is-necessarily-permanent/
- **Date:** 2026-03-09 / 2026-03-22
- **Verbatim excerpt:** "Game stability and challenge level are monitored in real time through a telemetry system embedded in the software code… Once a match is completed, whether by victory or defeat, the system sends anonymous data to the developer's servers, detailing which cards were used most, which enemies caused the most damage and the average time spent on each route on the map. This statistical information forms the basis for weekly balance updates."
- **Context:** This is the market leader's playbook — and it is descriptive analytics, not deep ML. A small team can replicate the telemetry half trivially and *differentiate* with the optimization half (their advantage).
- **Confidence:** Medium-High (secondary press source, but consistent with Mega Crit's public balance cadence).

### E1.7 — Community telemetry platforms already compute per-card win-rate deltas
- **Claim:** Third-party trackers (metabot.gg, untapped.gg-style) publish per-card win rate, pick rate, and pick-vs-skip win-rate differentials for StS2 — e.g., the card "Machine Learning" shows 31.5% win rate vs 14.4% deck average, +10.8% pick-vs-skip differential.
- **Source:** metabot.gg card stats; sts2.untapped.gg
- **URL:** https://metabot.gg/en/slay-the-spire-2/card/machine_learning ; https://sts2.untapped.gg/en/cards/defect/machine-learning
- **Date:** 2026-08
- **Verbatim excerpt:** "Runs that picked it win 32.9% (79 decided runs) against 22.1% for runs that skipped it (113 decided runs) — a +10.8% difference, and a +9.6% pick lift once sample size is accounted for."
- **Context:** Demonstrates that per-card pick/win telemetry with selection-effect correction ("once sample size is accounted for") is the de-facto balance metric in this genre. A dev who builds this natively (plus *contextual* stats: win rate conditional on act, ascension, deck composition) is ahead of the community tools.
- **Confidence:** High (live data products).

---

## 2. Procedural Content Generation via ML / Optimization

### E2.1 — PCGML survey: the canonical map of ML-based content generation
- **Claim:** PCGML = "the generation of game content using machine learning models trained on existing content"; applicable directly to "cards in collectible card games"; uniquely supports repair, critique, and content analysis; open problems include learning from small datasets and lack of training data.
- **Source:** Summerville et al., "Procedural Content Generation via Machine Learning (PCGML)," IEEE Transactions on Games 10(3), 2018
- **URL:** https://arxiv.org/abs/1702.00539
- **Date:** 2017-02-02 (arXiv), published 2018
- **Verbatim excerpt:** "We focus on what is most often considered functional game content, such as platformer levels, game maps, interactive fiction stories, and cards in collectible card games… In addition to using PCG for autonomous generation, cocreativity, mixed-initiative design, and compression, PCGML is suited for repair, critique, and content analysis… Finally, we discuss open problems in PCGML, including learning from small data sets, lack of training data…"
- **Context:** The small-data caveat is crucial for an indie: your own corpus is maybe 200–500 cards — far below what naive generative training needs. Implication: use ML for *evaluation/critique/repair* of optimization-generated content rather than as the primary generator.
- **Confidence:** High.

### E2.2 — Solver/constraint-based PCG (ASP) is practical and used commercially
- **Claim:** Answer-set programming and other declarative constraint approaches let designers specify design spaces declaratively and let off-the-shelf solvers generate content; used by commercial developers (e.g., Zubek for characters/items) and for complete-game generation with critique.
- **Source:** Horswill, "Answer Set Programming for PCG" (CEUR 2022); Smith & Mateas, "Answer Set Programming for Procedural Content Generation" (IEEE T-CIAIG)
- **URL:** https://ceur-ws.org/Vol-3217/paper19.pdf ; https://adamsmith.as/papers/tciaig-asp4pcg.pdf
- **Date:** 2022 (CEUR); Smith & Mateas 2011
- **Verbatim excerpt:** "Declarative programming languages (e.g. constraint programming, Prolog, ASP) are very attractive for PCG. They allow a designer to describe the choices involved in generating an artifact, along with constraints on the relationships between those choices, leaving it to the system to find examples (models) that satisfy those constraints. They have been used successfully both by commercial game developers (Zubek & Viglione, 2021) and non-programmers… for generation of characters, in-game items, character relationship maps…"
- **Context:** For a deckbuilder, constraint solvers (ASP, or simpler: CP-SAT / Z3 / python-constraint) are the *most* practical "optimization as PCG" technique: generate card reward sets, shop inventories, event tables, enemy encounters subject to hard constraints (energy curve, color mix, synergy prerequisites) — no training data needed.
- **Confidence:** High.

### E2.3 — Learned card generators exist but produce unbalanced/unplayable cards without simulation
- **Claim:** RoboRosewater (RNN trained on Magic cards) generates creative but often unbalanced/unplayable cards; Mystical Tutor is a mixed-initiative MTG card-completion tool; Chaos Cards couples grammatical generation with a *playable* representation enabling simulation-based evaluation.
- **Source:** "Rule Synergy Analysis using LLMs: State of the Art and Implications" (arXiv 2508.19484) related-work; Vice on RoboRosewater
- **URL:** https://ar5iv.labs.arxiv.org/html/2508.19484 ; https://www.vice.com/en/article/these-surreal-magic-the-gathering-cards-were-made-by-a-robot/
- **Date:** 2025 (arXiv); Vice article 2024-07-28
- **Verbatim excerpt:** "RoboRosewater's primary goal is to imitate the text representations of cards in Hearthstone, without considering game balance or the interactions between cards. This results in the generation of creative and novel cards, but many of them are unbalanced or even unplayable… Chaos Cards uses a grammatical model to generate both the card description and a playable version of the card, which allows the system to evaluate the cards through a simulation-based approach."
- **Context:** The clear lesson: pure ML card generation without a simulation loop is a gimmick; generation + simulation-based evaluation is the research-grade path. Also relevant: LLMs perform poorly at static card-synergy reasoning ("LLMs struggle when tasked with answering questions about a game given its state and rules" — BoardgameQA), so don't rely on an LLM to judge card balance.
- **Confidence:** High.

### E2.4 — PCGRL: RL as the generator, searching the space of generators
- **Claim:** PCG via Reinforcement Learning (Khalifa et al. 2020) trains an agent that edits content step-by-step toward a reward (e.g., playability/balance), replacing slow evolutionary search at inference time; in Sokoban experiments PCGRL gave >80% playable puzzles with high diversity.
- **Source:** Khalifa, Bontrager, Earle, Togelius, "PCGRL" (AAAI AIIDE 2020), as surveyed in Zakaria et al. experimental study
- **URL:** https://liu.diva-portal.org/smash/get/diva2:1988913/FULLTEXT02.pdf (survey citing Khalifa et al.)
- **Date:** 2020 (PCGRL); survey 2025
- **Verbatim excerpt:** "According to Khalifa et al., one of the main reasons that PCG approaches based on search and optimization have not been applied widely in the game industry is that they take too much time. The authors propose procedural content generation with reinforcement learning (PCGRL)… An important difference between other PCG approaches and PCGRL is that the latter searches the space of game content generators (or 'policies') instead of the space of game content." / "Some methods, such as PCGRL, gave more than 80% playable puzzles, high diversity, and few duplicates."
- **Context:** Attractive if you want *runtime* content generation (daily seeds, endless modes): train offline, ship a small policy network (~MBs via ONNX) that generates balanced encounters in milliseconds.
- **Confidence:** High.

### E2.5 — Mixed-initiative design tools measurably improve designer output
- **Claim:** RL Brush (RL-based level-editing suggestions) kept users engaged longer and produced more playable, more complex levels; Sentient Sketchbook, Tanagra, Morai Maker, and the Unity "Level Building Sidekick" package show the mixed-initiative pattern works with indie studios.
- **Source:** Delarosa et al., "Mixed-Initiative Level Design with RL Brush"; "Boosting Mixed-Initiative Co-Creativity in Game Design: A Tutorial" (arXiv 2401.05999); "An AI-Assisted Level Editor Package for Unity" (AIIDE)
- **URL:** https://par.nsf.gov/servlets/purl/10231866 ; https://arxiv.org/html/2401.05999v2 ; https://ojs.aaai.org/index.php/AIIDE/article/download/27535/27308/31586
- **Date:** 2021 (RL Brush); 2024 tutorial
- **Verbatim excerpt:** "The results show that users using the AI suggestions stay around longer and their created levels on average are more playable and more complex than without." / LBS: "a mixed-initiative procedural content generation tool built by our research lab in association with four small independent game studios."
- **Context:** For a 1–3 person team, the mixed-initiative framing is the sweet spot: your optimizer proposes card/enemy/encounter variants + metrics; the human (you) accepts/rejects. You are the tool's only user, so UX cost is minimal.
- **Confidence:** High.

---

## 3. Player Modeling & Difficulty Adaptation

### E3.1 — DDA measurably improves experience, but hidden vs. upfront matters
- **Claim:** DDA produces better overall game experiences than static difficulty; ramping (system-oriented) DDA reduced self-consciousness but lowered perceived control vs. player-oriented DDA; separate work shows disclosing DDA changes achiever-type players' sense of accomplishment.
- **Source:** "Comparing Effects of Dynamic Difficulty Adjustment Systems on Video Game Experience" (CHI PLAY); Aalto thesis on hidden vs. upfront DDA (2025); MDPI multiplayer-learning DDA study (2026)
- **URL:** https://dl.acm.org/doi/10.1145/3116595.3116623 ; https://aaltodoc.aalto.fi/items/940fd4e0-96c6-491a-8613-e0983008f1cf ; https://www.mdpi.com/2414-4088/10/9/90
- **Date:** 2017 (CHI PLAY); 2025-06-04; 2026-08-29
- **Verbatim excerpt:** "The presence of DDA was found to produce better overall game experiences. However, we found that players in the rDDA condition experienced less self-consciousness and more transformation of time but a lower sense of control compared to the players in the pDDA condition."
- **Context:** Deckbuilder-relevant design choice: Slay the Spire's Ascension system is *player-oriented explicit* difficulty; hidden DDA risks alienating the hardcore audience that drives roguelike reviews. Recommendation: explicit adaptive assists (e.g., optional "the game detected you're struggling" offers) over silent rubber-banding.
- **Confidence:** High.

### E3.2 — Churn/retention prediction is mature; Day-0 telemetry suffices
- **Claim:** Day-0 behavioral telemetry (session behavior, progression, economy interactions) predicts next-day churn; top features are active time span (0.161), total session duration, session count; standard models (logistic regression, RF, XGBoost) suffice; literature reports AUC >0.99 in some F2P studies.
- **Source:** Abbasi (Univ. of Oulu MSc thesis, 2026); Runge et al., "Rapid Prediction of Player Retention in Free-to-Play Mobile Games" (arXiv 1607.03202); Bilski survey (PAN journal)
- **URL:** https://oulurepo.oulu.fi/bitstream/handle/10024/63513/nbnfioulu-202606164365.pdf ; https://arxiv.org/pdf/1607.03202v1 ; https://journals.pan.pl/Content/138478/12-5414-Bilski-sk.pdf
- **Date:** 2026-05-22; 2016; recent survey
- **Verbatim excerpt:** "The most important feature was active time span, with an importance score of 0.1610… Its significance indicates that early churn depends not only on play duration but also on whether the player returns to the game throughout the first day." / Runge et al.: "F2P games generally lose a majority of the players to churn within the first few days after an install."
- **Context:** For a *premium* deckbuilder, "churn" maps to refund-risk and review sentiment in the first 2 hours, and to long-tail retention for EA content updates. Gradient-boosted trees on run telemetry are enough — no deep learning required.
- **Confidence:** High.

### E3.3 — Slay the Spire win prediction from run state is demonstrated
- **Claim:** ML models (XGBoost, NN, RF) predict StS run outcomes at up to 72.86% accuracy (vs 61% baseline, +16.47% relative); separate floor-level work on 126k runs (~3M floors) using SVD deck embeddings + LSTMs shows win probability becomes reliably separable by ~floor 35, enabling "choke point" detection.
- **Source:** van Koppen, "Predicting a successful run in Slay the Spire" (UvT thesis); Russoniello, sts-win-pipeline GitHub project
- **URL:** http://arno.uvt.nl/show.cgi?fid=169629 ; https://github.com/JoeyRussoniello/sts-win-prediction
- **Date:** 2022 (thesis); 2025-11-06 (GitHub)
- **Verbatim excerpt:** "The machine learning techniques achieved a 16.47% improvement in predictive accuracy compared to the baseline, with the extent of correctly predicting a successful run being as high as 72.86%." / "Win probability becomes reliably separable by ~Floor 35… successfully finding 'choke points' where a run is no longer likely to win."
- **Context:** Directly transferable: a win-probability model over (deck, relics, act, HP) powers (a) balance analytics (which cards correlate with winning), (b) a player-facing "run strength" coach, (c) DDA signals. Gradient boosting + embeddings is indie-scale cheap.
- **Confidence:** High (two independent corroborating projects).

---

## 4. AI Opponents / Autoplay Testing

### E4.1 — RL autoplay agents beat human testers on speed for QA
- **Claim:** A curiosity-driven RL agent built inside Unreal Engine 5 fully explored levels and found all collision bugs "five times faster than the human" tester; authors propose economy balancing via AI as a next step.
- **Source:** Aalto MSc thesis, "Level QA Testing with Curiosity-Driven AI Agents"
- **URL:** https://aaltodoc.aalto.fi/bitstreams/61e51a64-1de6-451c-aace-0c4fc443baa4/download
- **Date:** ~2023
- **Verbatim excerpt:** "While both the AI agent and the human tester managed to find all collision bugs, the agent was five times faster than the human… using AI to balance a game's economy would be useful for the industry, allowing designers to iterate faster on the mechanics."
- **Confidence:** Medium-High (single thesis, but consistent with industry vendor claims below).

### E4.2 — 2026 industry practice: agentic playtesting economics and pitfalls
- **Claim:** Commercial RL-playtesting engagements quote €40K–€200K budgets; studios "typically reduce manual QA hours by 30-50% on regression testing cycles"; the cardinal failure mode is no headless/resettable build: "Do not invest in RL playtesting if your game lacks a fast, resettable headless build environment, training costs will dwarf any QA savings."
- **Source:** altitud.io use-case page "Reinforcement Learning Game Playtesting Agent"; aiconjured 2026 QA tools guide; thecodersblog "Agentic AI: The Future of Automated Game Playtesting (2026)"
- **URL:** https://altitud.io/use-cases/rl-automated-game-playtesting ; https://aiconjured.com/ai-game-dev-tools/playtesting-qa/ ; https://thecodersblog.com/agentic-ai-for-game-playtesting-2026/
- **Date:** 2026-07-24; 2026-06-17; 2026-04-29
- **Verbatim excerpt:** "Agents can run 24/7 across multiple build versions in parallel, compressing pre-release QA timelines by several weeks. Balance insights derived from agent play data also feed directly into game design iteration loops." / "Reward function is poorly designed, causing agents to exploit narrow loops rather than explore realistic player behaviour."
- **Context:** For a deckbuilder, the game logic is already a discrete state machine — a headless simulator is cheap to build (much cheaper than for 3D action games). This is exactly why card games are the best indie RL-testing target. The €40K vendor route is irrelevant; DIY is feasible because the simulator doubles as your balance-search engine.
- **Confidence:** Medium (vendor-authored, self-interested; directionally consistent with academic work).

### E4.3 — Self-play RL for card games works at research scale (LOCM/RLCard)
- **Claim:** Self-play PPO agents for collectible card game battling (Legends of Code and Magic) "play many entire battles per second"; RLCard library benchmarks DQN/NFSP/DMC on card games with DMC as top performer; ByteRL agents are exploitable, motivating exploitability testing of your own agents.
- **Source:** Vieira et al., "Exploring Deep Reinforcement Learning for Battling in CCGs" (SBGames 2022); "Learning to Beat ByteRL: Exploitability of Collectible Card Game Agents" (arXiv 2404.16689); Stockholm Univ. UNO RLCard thesis (2024)
- **URL:** https://homepages.dcc.ufmg.br/~ronaldo.vieira/assets/pdf/sbgames-2022.pdf ; https://arxiv.org/html/2404.16689v1 ; https://www.diva-portal.org/smash/get/diva2:1955734/FULLTEXT01.pdf
- **Date:** 2022; 2024-04-25; 2024
- **Verbatim excerpt:** "While our agents' performance does not reach the current state-of-the-art, they act considerably faster, being able to play many entire battles per second."
- **Context:** Throughput matters more than superhuman skill for balance testing: thousands of fast games >> a few brilliant ones. A greedy/MCTS-lite heuristic bot at 1000 games/sec on one core is the right first target; RL only if heuristic bots miss strategies.
- **Confidence:** High.

### E4.4 — Slay the Spire specifically: full RL/LLM autoplay stacks exist
- **Claim:** (a) A DQN-micro + NN-macro + HP-loss-prediction architecture beat Slay the Spire "over 100 times before training was stopped"; (b) multiple community projects let LLMs (GPT-4/Claude) play StS/StS2 via the Communication Mod / STS2MCP (localhost REST API exposing full game state); (c) ClawTheSpire combines an exhaustive combat solver with a local-LLM strategic advisor (Ollama qwen3:8b).
- **Source:** milesoram.github.io StS ML project; AdrianNO1/SlayTheSpireAI; Gennadiyev/STS2MCP; dbyrne/ClawTheSpire
- **URL:** https://milesoram.github.io/slay-the-spire-ml-project.html ; https://github.com/AdrianNO1/SlayTheSpireAI ; https://github.com/Gennadiyev/STS2MCP ; https://github.com/dbyrne/ClawTheSpire
- **Date:** 2024-06-26; 2026-03-06; 2026-04-03
- **Verbatim excerpt:** "Ultimately, the project succeeded in beating the game over 100 times before training was stopped." / STS2MCP: "A mod for Slay the Spire 2 that lets AI agents play the game. Exposes game state and actions via a localhost REST API… Claude Sonnet 4.6 uses slightly more than 8M tokens… for a full run."
- **Context:** Proves feasibility end-to-end for the exact target genre, and provides reference architectures: hybrid (search for combat tactics + learned/heuristic policy for macro strategy) is the winning pattern. Also note the LLM token cost (8M tokens/run) — LLM-as-player is a research toy, not a testing tool; solver/RL bots are orders of magnitude cheaper per game.
- **Confidence:** High (multiple independent implementations).

---

## 5. Recommendation / Personalization Features

### E5.1 — Player-facing "eval bar" and deck analytics are live, proven products
- **Claim:** The sts-win-prediction project explicitly proposes an in-game "chess.com inspired 'Eval Bar' mod to communicate exactly what big-picture decisions tank win likelihood"; community StS2 companion apps already ship "live run tracker, deck analyzer, run analytics" locally.
- **Source:** JoeyRussoniello/sts-win-prediction GitHub; GitHub topic slay-the-spire-2 (local-first companion app listing)
- **URL:** https://github.com/JoeyRussoniello/sts-win-prediction ; https://github.com/topics/slay-the-spire-2
- **Date:** 2025-11-06; 2026-10-02
- **Verbatim excerpt:** "Integrate predictor engine in game with a chess.com inspired 'Eval Bar' mod to communicate exactly what big-picture decisions tank win likelihood" / "Local-first STS2 companion — card/relic/enemy browser, live run tracker, deck analyzer, run analytics, overlay mode."
- **Context:** The competitive gap: community mods do this *outside* the game. A first-party integrated run-strength coach / post-run breakdown ("your win probability peaked at 78% before you skipped the shop") is a genuine differentiating feature requiring only a GBM/embedding model trained on your own simulation + telemetry data.
- **Confidence:** High.

### E5.2 — LLM card/synergy reasoning is weak; don't use LLMs as the balance oracle
- **Claim:** "Using LLM agents for this type [rule synergy] reasoning may result in poor performance… LLMs struggle when tasked with answering questions about a game given its state and rules" (BoardgameQA benchmark).
- **Source:** "Rule Synergy Analysis using LLMs: State of the Art and Implications," arXiv 2508.19484
- **URL:** https://ar5iv.labs.arxiv.org/html/2508.19484
- **Date:** 2025
- **Verbatim excerpt:** "While the idea of static evaluation has potential benefits, our results show that using LLM agents for this type reasoning may result in poor performance… one challenge of our work is that card synergy detection and, more generally, reasoning about game design rules requires reasoning about general implications of a rule, which means that the LLM must infer the broader implications of game rules without explicit game state information."
- **Context:** LLMs are fine for *explaining* analytics to players in natural language (run-summary generation) but should not evaluate balance/synergy numerically — use your simulator/ML models for numbers, LLM only for narration.
- **Confidence:** High.

### E5.3 — Deck recommendation for player collections works with EA + NN fitness
- **Claim:** Evolutionary algorithms with a neural-network fitness function can generate good Hearthstone decks tailored to an individual player's card collection.
- **Source:** Young, "Generating the Best Hearthstone Decks for a Player's Collection via Artificial Intelligence" (Trinity Univ. honors thesis, 2022)
- **URL:** https://digitalcommons.trinity.edu/compsci_honors/63/
- **Date:** 2022-06-17
- **Verbatim excerpt:** "In this paper, we examine the capability to generate decks in Hearthstone, a CCG, for individual players based on their cards using Evolutionary Algorithms (EA) with a neural network fitness function. In these experiments, the approach shows a promising result that EA algorithms can generate good decks for a players collection."
- **Context:** Maps to a deckbuilder feature: "suggested pick" recommendations conditioned on the player's current deck/relics — the NN fitness function is your win-probability model from §3.3.
- **Confidence:** Medium (single honors thesis, but technique is standard).

---

## 6. Practical Indie-Scale Implementation

### E6.1 — Godot RL Agents: mature, MIT-licensed, ONNX export path
- **Claim:** Godot RL Agents provides a Gym interface with wrappers for Stable Baselines3 / Ray RLlib / Sample Factory / CleanRL, ~12k interactions/sec on 4 CPU cores, and experimental ONNX export so trained agents run in-game without Python.
- **Source:** Beeching et al., arXiv 2112.03636; edbeeching/godot_rl_agents GitHub
- **URL:** https://arxiv.org/abs/2112.03636 ; https://github.com/edbeeching/godot_rl_agents
- **Date:** 2021-12-07; actively maintained
- **Verbatim excerpt:** "The interface is relatively performant, with 12k interactions per second on a high end laptop computer, when parallized on 4 CPU cores." / "The latest version of the library provides experimental support for onnx models with the Stable Baselines 3, rllib, and CleanRL training frameworks."
- **Confidence:** High.

### E6.2 — ONNX Runtime is the deploy-anywhere inference layer (Unity Sentis caveats)
- **Claim:** ONNX Runtime runs PyTorch/TF-exported models across CPU/GPU/mobile with C#/C++ APIs ("Train in Python but deploy into a C#/C++/Java app"); Unity's Sentis/Inference Engine is easier cross-platform (incl. consoles) but has ONNX operator-coverage gaps ("the ONNX models may not work on Sentis despite running on ONNX Runtime").
- **Source:** onnxruntime.ai docs; Unity forum "Sentis vs Onnxruntime"; asus4 Medium "ONNX Runtime on Unity"
- **URL:** https://onnxruntime.ai/docs/ ; https://discussions.unity.com/t/sentis-vs-onnxruntime/299328 ; https://medium.com/@asus4/onnx-runtime-on-unity-a40b3416529f
- **Date:** 2023-10-05 forum; ongoing docs
- **Verbatim excerpt:** "Deploy a classic ML Python model in a C#/C++/Java app." / Unity staff: "On anything not cuda onnxruntime won't work on the GPU. On consoles onnxruntime won't work… Sentis you code it once and can deploy to any platform you want." / "Sentis utilizes the ONNX format. However, the actual implementation is developed by Unity. This leads to differences in supported operators."
- **Context:** Practical guidance: desktop-only deckbuilder → ONNX Runtime (or Godot RL plugin); multi-platform/console → Sentis with early operator-compatibility testing, or just ship simple models (GBM exported as tables/small MLPs) that any runtime handles.
- **Confidence:** High.

### E6.3 — GameAnalytics: free, engine-agnostic telemetry incl. Godot SDK; GDPR-ready
- **Claim:** GameAnalytics offers a free core tier ("no usage caps, no time limits"), official Godot and Unity SDKs, 60+ prebuilt KPIs, funnels, cohorts, custom events, "GDPR-Ready & Privacy First, No personal data tracked by default"; paid PipelineIQ tier reaches $499/month for raw export/warehouse.
- **Source:** GameAnalytics Unity Asset Store listing; Godot Asset Library; mitzu.io 2026 comparison; tech-insider.org 2026 comparison
- **URL:** https://assetstore.unity.com/packages/sdk/gameanalytics-fast-free-game-analytics-1501035 ; https://godotengine.org/asset-library/asset/5162 ; https://mitzu.io/post/top-5-gaming-analytics-tools-to-use/
- **Date:** 2026-05-18 (Godot SDK 3.0.1); 2026-01-05
- **Verbatim excerpt:** "The Unity SDK and core analytics features (like real-time dashboards, custom events, retention, monetization tracking, funnels, cohorts, AB testing, remote configs, etc.) are 100% free at any scale." / "Cross-engine studios shipping to Unity, Godot, and native mobile simultaneously lean toward GameAnalytics specifically because its SDK coverage spans engines that Unity Analytics simply doesn't reach."
- **Context:** Unity Gaming Services Analytics is free to 50K MAU. For a solo dev: use GameAnalytics free tier for dashboards, but ALSO log raw run events to your own pipeline (NDJSON→DuckDB/Parquet) — your ML models need raw event access that free dashboards don't expose well.
- **Confidence:** High.

### E6.4 — LLM NPC/dialogue economics at indie scale (2026 numbers)
- **Claim:** Budget-tier LLM dialogue costs ~$0.00007–$0.00018 per NPC line (~$0.007–0.018 per player-hour at 100 lines/hr); DeepSeek V3.2 at $0.42/M output tokens with 80–150ms latency; a typical indie with 50 NPCs/100hr dialogue ≈ $8–15/month via gateway; a single RTX 5090 (24GB) serves ~50 concurrent 7B-model conversations with ~80ms time-to-first-token. Mandatory production practices: deterministic local fallback tree, per-session/per-day/per-key budget caps, output sanitizer, streaming, caching.
- **Source:** gamineai.com "Your First LLM-Driven NPC Dialogue with a Hard Fallback Net (Unity + Godot 2026)"; gigagpu.com NPC dialogue GPU analysis; intelli-verse-x.ai pricing comparison; holysheep DeepSeek integration guide; kanopylabs AI-for-gaming limits
- **URL:** https://gamineai.com/blog/your-first-llm-npc-dialogue-system-hard-fallback-net-unity-godot-2026-beginner-build ; https://gigagpu.com/game-npc-dynamic-dialogue-gpu/ ; https://intelli-verse-x.ai/blogs/cheapest-llm-api-ai-npc-dialogue-games-2026 ; https://kanopylabs.com/blog/ai-for-gaming-npc-generation-qa-live-ops
- **Date:** 2026-05-11; 2026-04-16; 2026-08-22; 2026-08-25
- **Verbatim excerpt:** "A player who triggers 100 NPC lines in an hour costs ~$0.007 to $0.018 per hour at the live path… The math fails when: You ship without a budget cap… without caching… without per-session and per-day caps in the proxy. Three layers, not one." / "Player-facing dialogue generation demands ultra-low latency — responses must begin streaming within 200ms to maintain immersion. A 7B model provides the best latency-quality balance."
- **Context:** LLM features are now economically viable for indie *if* engineered with fallbacks and caps. For a deckbuilder, stronger fits than NPC chatter: dynamic event-text variation, LLM-generated run summaries ("post-mortem narrative"), localization QA.
- **Confidence:** Medium-High (multiple consistent 2026 practitioner sources; pricing volatile).

### E6.5 — AI-assisted localization QA is an established, low-risk LLM use
- **Claim:** AI-assisted LQA pre-screens translations (grammar, terminology consistency, cultural sensitivity, quality scoring) so humans review only flagged strings; computer-vision models detect in-game text overflow/truncation; WMT24 showed Claude 3.5-Sonnet top in 9/11 language pairs.
- **Source:** Gridly blog, "How AI-assisted game LQA transforms the industry"
- **URL:** https://www.gridly.com/blog/ai-assisted-game-lqa-transformation-localization-quality-assurance/
- **Date:** 2026-08-26
- **Verbatim excerpt:** "AI-assisted LQA transforms this workflow by introducing automated pre-screening… Algorithms assign confidence scores to each translation, prioritizing low-scoring strings for human review."
- **Context:** Card games are text-dense (hundreds of cards × N languages). LLM-based consistency/overflow QA is cheap, offline-batch (no runtime latency concerns), and high-ROI for a tiny team.
- **Confidence:** Medium-High (vendor blog, but practice is industry-standard).

---

## 7. Where ML Is NOT Worth It for a 1–3 Person Team (Honest Assessment)

### E7.1 — PCGML's own survey warns about small-data regimes
- **Claim:** Open problems in PCGML include "learning from small data sets, lack of training data" — an indie's own content corpus is far too small to train reliable generative models from scratch.
- **Source:** Summerville et al. PCGML survey (E2.1)
- **Verbatim excerpt:** "Finally, we discuss open problems in PCGML, including learning from small data sets, lack of training data, multilayered learning, style-transfer, parameter tuning."
- **Implication:** Don't train generative models on your own ~300 cards. Use optimization (evolution/QD/constraints) with simulation-based evaluation instead; ML plays the evaluator/critic role.
- **Confidence:** High.

### E7.2 — RL playtesting fails without a headless build; vendor economics don't fit indies
- **Claim:** "Do not invest in RL playtesting if your game lacks a fast, resettable headless build environment, training costs will dwarf any QA savings"; typical vendor budget €40K–€200K; reward misdesign leads agents to exploit narrow loops.
- **Source:** altitud.io (E4.2)
- **Implication:** Don't buy playtesting-as-a-service; don't RL-train against the full engine. DO build a lightweight headless combat simulator (deckbuilder logic is discrete and cheap) — without it, skip RL entirely.
- **Confidence:** Medium-High.

### E7.3 — LLM-as-balance-judge and LLM-as-player are not worth it
- **Claim:** LLMs perform poorly at card-synergy/game-rule reasoning (E5.2); LLM playthroughs cost ~7–8M tokens per StS2 run (STS2MCP, E4.4).
- **Implication:** Don't use LLMs for numerical balance evaluation or automated playtesting. Solver/GBM/RL tools are 3–4 orders of magnitude cheaper per evaluation and more accurate.
- **Confidence:** High.

### E7.4 — Hidden DDA and live LLM NPCs carry genre-specific risks
- **Claim:** Hidden DDA reduces perceived control and can devalue achievement for achiever-type players (E3.1); live LLM NPCs are "culturally wrong" for cozy/predictability-driven games, need jailbreak red-teaming, topic blocklists, disclosure policies, and <1.5s latency budgets (viblo.asia practitioner's guide, 2026-07-22).
- **Source:** https://viblo.asia/p/building-social-games-with-ai-the-practitioners-guide-37LdegqDVov
- **Verbatim excerpt:** "An LLM NPC is the opposite: stochastic, novel, sometimes inconsistent… Players will ask Pierre about Bitcoin, Pierre will answer, the immersion breaks." / checklist: "Latency budget under 1.5s… Cost budget: $0.001–0.01 per turn × millions of turns. Model this before committing. Jailbreak red-team before launch."
- **Implication:** For a deckbuilder (strategy-audience, fairness-sensitive), skip hidden rubber-banding and real-time NPC dialogue entirely; they're low-impact and high-risk here.
- **Confidence:** Medium (practitioner opinion, but well-reasoned and consistent with academic DDA findings).

### E7.5 — Deep learning is unnecessary for churn/win prediction at indie data volumes
- **Claim:** Across churn literature, "gains often come more from better labels and features than from fancy models"; gradient-boosted trees offer "easy deployment, and stable monitoring."
- **Source:** Abbasi thesis (E3.2) quoting Wang et al. and Singh et al.
- **Implication:** XGBoost/LightGBM + good event schema beats deep nets for all your tabular telemetry tasks. Reserve deep learning for nothing; reserve *any* ML for problems where the simulator can't answer the question directly.
- **Confidence:** High.

---

## Synthesis — Prioritized ML/Optimization Feature Roadmap (impact × feasibility for 1–3 devs)

Ranking principle: leverage the unique structural advantage of a deckbuilder — the game logic is a **discrete, cheap-to-simulate state machine**, so a headless simulator gives you thousands of games/sec, which in turn powers optimization, ML training data, and automated testing from one artifact.

### Tier 1 — Build first (highest impact × feasibility)

**F1. Headless combat/run simulator + heuristic autoplay bot.**
*The keystone artifact.* Reimplement combat + map decisions as a pure-logic library (Godot: shared GDScript/C# module runnable without rendering; Unity: plain C# assembly). Add a greedy/MCTS-lite bot (score states by expected HP loss + deck tempo; cf. the milesoram StS architecture and ClawTheSpire's exhaustive combat solver [^E4.4^]). Target ≥1,000 games/sec/core. Everything below consumes this.
- Effort: 2–6 weeks. Payoff: unlocks F2–F5.

**F2. Evolutionary/QD balance search over cards, enemies, relics.**
Use the simulator as fitness function; evolve card stat-blocks / enemy encounters with NSGA-II-style multi-objective search (fairness: win-rate spread across archetypes ≈ 50%; excitement: game-length variance, comeback frequency [^E1.1^]) — or MAP-Elites with behavioral descriptors (archetype, skill-intensity, cost-curve) to get an *archive* of diverse viable designs [^E1.4^]. Run nightly on spare cores; review Pareto front each morning (mixed-initiative, [^E2.5^]).
- Effort: 2–4 weeks after F1. This is the clearest "math optimization as competitive advantage" play: Mega Crit does telemetry-driven hand-tuning [^E1.6^]; you do telemetry + automated search.

**F3. Automated regression testing of balance via agents.**
Every build/change: replay a fixed suite of N=10k simulated runs across seed grid with the bot; diff win-rate/HP-loss distributions vs. baseline build; flag cards whose pick-win delta shifted > threshold (cf. community per-card delta metrics [^E1.7^]). Combine RL/curiosity agents only if heuristic bots plateau [^E4.1^,^E4.3^].
- Effort: 1–2 weeks after F1. Directly replaces the most expensive indie resource: playtester hours.

**F4. Telemetry schema + analytics pipeline from day one.**
Event schema: run start/end, floor reached, card offered/picked/skipped, shop/event choices, damage taken per encounter, build version [^E1.6^]. Dual-write: GameAnalytics free tier (dashboards, funnels, retention; Godot+Unity SDKs, GDPR-ready [^E6.3^]) + own raw NDJSON→Parquet/DuckDB store for ML. During playtests/EA this yields the dataset for F5–F6.
- Effort: 1 week. Privacy: aggregate gameplay events only, anonymous IDs — stays comfortably within GDPR norms.

### Tier 2 — High impact, moderate effort (build during Early Access)

**F5. Win-probability / run-strength model (XGBoost/LightGBM on telemetry + simulation data).**
Features: x-hot deck vector (optionally SVD-embedded [^E3.3^]), relics, act/floor, HP, gold, ascension. Trained first on simulator data, fine-tuned on player telemetry. Expected ~70%+ accuracy [^E3.3^]. Powers:
- (a) **Balance analytics 2.0**: card pick-win lift with context conditioning (better than raw community trackers [^E1.7^]);
- (b) **In-game "run coach"**: post-run breakdown — "win probability peaked at 78% at floor 22; skipping the shop cost ~9%" (chess.com eval-bar pattern [^E5.1^]) — a marketable feature;
- (c) **Pick recommendations**: EA + NN-fitness deck advice conditioned on current deck [^E5.3^].
- Effort: 2–3 weeks. Deploy in-game via ONNX (desktop) or Sentis (console ports) [^E6.2^]; a GBM can also be exported as a plain lookup/tree in GDScript/C#.

**F6. Constraint-based content generation (ASP/CP-SAT) for offers, shops, encounters, events.**
Declaratively encode design constraints (energy curve coverage, synergy prerequisites, rarity distribution, no-dead-pick guarantees) and generate reward sets/shops/encounter tables with a solver [^E2.2^]. Zero training data needed; deterministic and debuggable — strictly safer than PCGML for an indie corpus [^E7.1^]. Optionally upgrade the generator to a trained PCGRL policy later if runtime generation speed becomes the bottleneck [^E2.4^].
- Effort: 1–3 weeks.

**F7. Explicit, opt-in difficulty adaptation (not hidden DDA).**
Use the F5 model to detect struggling players in real time; offer *visible* assists (e.g., an optional "the Spire shows mercy" toggle that slightly improves card-offer quality). Research says DDA helps experience but hidden DDA hurts perceived control and achiever satisfaction [^E3.1^,^E7.4^] — so make it a feature, not a secret.
- Effort: 1 week on top of F5.

### Tier 3 — Cheap LLM services (offline/batch, not runtime-critical)

**F8. LLM-assisted content authoring + localization QA (dev-side only).**
Batch jobs: card flavor-text drafts, event-text variation seeds, terminology-consistency and text-overflow QA across languages [^E6.5^]. Human-in-the-loop editing; ~40–60% writing time savings reported for hybrid workflows [^E6.4^]. No runtime latency or safety surface. Cost: tens of $/month.
- Effort: days. Do it.

**F9. LLM-generated post-run summaries ("run obituary").**
Feed structured run stats (not raw gameplay) to a budget LLM with a strict prompt template; generate a shareable narrative summary. Numerical judgments come from F5's model, the LLM only narrates [^E5.2^]. With caching + per-day caps, ≈$0.0001–0.001/run [^E6.4^]. Social-shareable = organic marketing.
- Effort: 1–2 weeks. Guardrails: fallback to template text, budget caps, no free-form player input into the prompt.

### Tier 4 — Explicitly NOT worth it (with reasons)

| Idea | Why not |
|---|---|
| Generative ML trained on your own card corpus | Small-data regime; PCGML survey itself flags it as an open problem [^E7.1^]. Use search/constraints instead. |
| RL training inside the full engine / vendor playtesting SaaS | No headless env → training costs dwarf QA savings; €40K–€200K vendor budgets [^E7.2^]. Simulator first. |
| LLM as balance judge or autoplay tester | Poor game-rule reasoning [^E5.2^]; ~8M tokens/run [^E4.4^] vs. ~0 cost for simulator bots. |
| Real-time LLM NPC dialogue | Low relevance for a deckbuilder; latency, jailbreak, disclosure, consistency burdens [^E7.4^]. |
| Hidden rubber-band DDA | Hurts perceived control; risks the hardcore audience that drives roguelike reviews [^E3.1^]. |
| Deep learning for telemetry prediction | GBMs win on tabular indie-scale data; "gains come from labels and features, not fancy models" [^E7.5^]. |

### Strategic bottom line
The defensible advantage for a math/ML-fluent solo dev is **not** shipping flashy runtime AI — it is compressing the *design iteration loop*: simulator (F1) → automated balance search (F2) → regression bots (F3) → telemetry-fed win models (F5) → solver-constrained content generation (F6). This stack turns card/enemy balancing — the single highest-labor, highest-risk activity in deckbuilder development (cf. Mega Crit's ongoing StS2 balance cadence [^E1.6^]) — from weeks of manual playtesting into an overnight batch job, and yields two player-facing differentiators (run coach, pick recommendations) as byproducts.

---

## Source list
[^E1.1^]: Volz et al., GECCO 2016 — https://arxiv.org/html/1603.03795v1
[^E1.2^]: García-Sánchez et al., IEEE CIG 2016 — https://jakubkowalski.tech/Projects/LOCM/literature/Garcia2016Evolutionary.pdf
[^E1.3^]: Optimizing Hearthstone Agents using EA, arXiv 2410.19681 (2024) — https://arxiv.org/html/2410.19681v1
[^E1.4^]: Gravina et al., PCG through Quality Diversity, IEEE CoG 2019 — https://quality-diversity.github.io/papers
[^E1.5^]: Game Balancing via PCG + MDP (AAAI AIIDE) — https://ojs.aaai.org/index.php/AIIDE/article/download/36856/38994/40933
[^E1.6^]: Mixvale on StS2 telemetry/balance (2026-03) — https://www.mixvale.com.br/2026/03/09/mega-crit-launches-slay-the-spire-2-early-access-with-new-co-op-mode-for-players-en/ ; PC Gamer (2026-03-22) — https://www.pcgamer.com/games/card-games/mega-crit-responds-to-the-panic-over-slay-the-spire-2s-1st-balance-pass-saying-these-changes-are-the-first-of-many-no-change-is-necessarily-permanent/
[^E1.7^]: metabot.gg StS2 card stats (2026-08) — https://metabot.gg/en/slay-the-spire-2/card/machine_learning ; sts2.untapped.gg — https://sts2.untapped.gg/en/cards/defect/machine-learning
[^E2.1^]: Summerville et al., PCGML, IEEE ToG 2018 — https://arxiv.org/abs/1702.00539
[^E2.2^]: Horswill, ASP for PCG (2022) — https://ceur-ws.org/Vol-3217/paper19.pdf ; Smith & Mateas — https://adamsmith.as/papers/tciaig-asp4pcg.pdf
[^E2.3^]: Rule Synergy Analysis using LLMs, arXiv 2508.19484 — https://ar5iv.labs.arxiv.org/html/2508.19484
[^E2.4^]: Khalifa et al., PCGRL (2020), via LiU survey — https://liu.diva-portal.org/smash/get/diva2:1988913/FULLTEXT02.pdf
[^E2.5^]: Delarosa et al., RL Brush — https://par.nsf.gov/servlets/purl/10231866 ; LBS Unity package — https://ojs.aaai.org/index.php/AIIDE/article/download/27535/27308/31586
[^E3.1^]: DDA comparison, CHI PLAY — https://dl.acm.org/doi/10.1145/3116595.3116623 ; Aalto hidden-vs-upfront DDA thesis (2025) — https://aaltodoc.aalto.fi/items/940fd4e0-96c6-491a-8613-e0983008f1cf
[^E3.2^]: Abbasi, Day-0 churn thesis (2026) — https://oulurepo.oulu.fi/bitstream/handle/10024/63513/nbnfioulu-202606164365.pdf ; Runge et al. — https://arxiv.org/pdf/1607.03202v1
[^E3.3^]: UvT StS win-prediction thesis — http://arno.uvt.nl/show.cgi?fid=169629 ; sts-win-prediction — https://github.com/JoeyRussoniello/sts-win-prediction
[^E4.1^]: Aalto curiosity-driven QA thesis — https://aaltodoc.aalto.fi/bitstreams/61e51a64-1de6-451c-aace-0c4fc443baa4/download
[^E4.2^]: altitud.io RL playtesting use case (2026-07) — https://altitud.io/use-cases/rl-automated-game-playtesting
[^E4.3^]: Vieira et al., DRL for CCG battling (2022) — https://homepages.dcc.ufmg.br/~ronaldo.vieira/assets/pdf/sbgames-2022.pdf ; ByteRL exploitability — https://arxiv.org/html/2404.16689v1
[^E4.4^]: StS ML project — https://milesoram.github.io/slay-the-spire-ml-project.html ; STS2MCP — https://github.com/Gennadiyev/STS2MCP ; ClawTheSpire — https://github.com/dbyrne/ClawTheSpire ; SlayTheSpireAI — https://github.com/AdrianNO1/SlayTheSpireAI
[^E5.1^]: https://github.com/JoeyRussoniello/sts-win-prediction ; https://github.com/topics/slay-the-spire-2
[^E5.2^]: https://ar5iv.labs.arxiv.org/html/2508.19484
[^E5.3^]: Young, Hearthstone deck generation thesis (2022) — https://digitalcommons.trinity.edu/compsci_honors/63/
[^E6.1^]: Godot RL Agents, arXiv 2112.03636 — https://arxiv.org/abs/2112.03636 ; https://github.com/edbeeching/godot_rl_agents
[^E6.2^]: ONNX Runtime docs — https://onnxruntime.ai/docs/ ; Sentis vs ONNXRuntime — https://discussions.unity.com/t/sentis-vs-onnxruntime/299328
[^E6.3^]: GameAnalytics Godot SDK — https://godotengine.org/asset-library/asset/5162 ; Unity Asset Store listing — https://assetstore.unity.com/packages/sdk/gameanalytics-fast-free-game-analytics-1501035
[^E6.4^]: gamineai LLM dialogue fallback guide (2026-05) — https://gamineai.com/blog/your-first-llm-npc-dialogue-system-hard-fallback-net-unity-godot-2026-beginner-build ; gigagpu NPC GPU (2026-04) — https://gigagpu.com/game-npc-dynamic-dialogue-gpu/ ; kanopylabs limits (2026-08) — https://kanopylabs.com/blog/ai-for-gaming-npc-generation-qa-live-ops
[^E6.5^]: Gridly AI-assisted LQA (2026-08) — https://www.gridly.com/blog/ai-assisted-game-lqa-transformation-localization-quality-assurance/
[^E7.4^]: viblo.asia Practitioner's Guide (2026-07) — https://viblo.asia/p/building-social-games-with-ai-the-practitioners-guide-37LdegqDVov

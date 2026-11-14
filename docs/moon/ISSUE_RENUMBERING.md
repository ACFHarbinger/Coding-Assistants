# Issue renumbering (2026-11-14)

The GitHub repository was deleted and recreated on 2026-11-14 after a history rewrite. Roadmap issues map as old − 24 and pipeline issues (old #142–#166) as old − 100, because four dependabot pull requests took numbers in between. Every reference to an old issue number in the CHANGELOG, the docs, commit messages and the agent bus maps as below. Project board 34 was kept; its items point at the new numbers.

| Old | New | Title |
| --- | --- | --- |
| #25 | #1 | Content tiers: allow T2 in the base-game validator and prompts |
| #26 | #2 | Paper prototypes P-A Allure (f) and P-B Stance (c), 20 cards each |
| #27 | #3 | Keep/wipe review of game/ and apply it (KEEP-WIPE-001) |
| #28 | #4 | CI: bump Godot pin 4.7.1 → 4.7.2 and add GDScript test/lint tooling |
| #29 | #5 | Rebuild game/ as a Godot 4.7.2 project on the kept skeleton |
| #30 | #6 | i18n from day one: all card and UI strings through translation CSV keys |
| #31 | #7 | Month-one art practice: Krita setup, Drawabox L0–L2, first paper-to-Krita transfers |
| #32 | #8 | Gate G1 (week 1): paper prototypes, rules v0, keep/wipe, CI green on Godot 4.7.2 |
| #33 | #9 | rules_core v0 in C++20: data-driven cards, seeded RNG, pure step API, replay log |
| #34 | #10 | rp_sim headless CLI with random and greedy policies (JSONL results) |
| #35 | #11 | Godot grey-box fight scene through the GDExtension |
| #36 | #12 | Card JSON schema and validator in CI (unknown effect = fail) |
| #37 | #13 | Gate G2 (week 2): rp_sim ≥1,000 games/min, deterministic replays, one digital fight |
| #38 | #14 | P-A Allure prototype in rules_core (meter, 8 Allure cards, T1 placeholders) |
| #39 | #15 | P-B Stance prototype: two-faced cards, stance flip, readable stance UI |
| #40 | #16 | Telemetry: versioned local JSONL events |
| #41 | #17 | EXP-001: is the Allure meter a real decision? |
| #42 | #18 | 20–30 AI concept references for character 1, logged in the asset register |
| #43 | #19 | Gate G3 (week 3): both prototypes digital, telemetry parses, EXP-001 logged |
| #44 | #20 | Playtests: cross-play plus 3–5 adult testers on both prototypes |
| #45 | #21 | Playtester builds (Linux and Windows) with crash and telemetry collection |
| #46 | #22 | HOOK-001: keep A, keep B or fuse them, and pick the month-two pair |
| #47 | #23 | Gate G4 (month-one exit): playtest results and HOOK-001 |
| #48 | #24 | Decision O2: is P2 confirmed, and from which date? |
| #49 | #25 | Decision O6: is the daily art hour inside the 10–15 h/week or on top? |
| #50 | #26 | Decision O1: AO-DLC shape (presentation-only, mechanics DLC, single AO SKU or re-theme) |
| #51 | #27 | Decision task EA-001: Early Access vs. full launch (O9) |
| #52 | #28 | Decision O4: review NoobAI-XL and FLUX.2 [dev] licences (month 3) |
| #53 | #29 | Decision O8/O14: mobile build content cut (after 1.0) |
| #54 | #30 | Epic: Month 2 — hook pair 2, EXP-002, MCTS bot, Steamworks |
| #55 | #31 | Epic: Month 3 — hook pair 3, licence review, character 1 concept sheet |
| #56 | #32 | Epic: Hook-testing pipeline (pairs 2–4) and HOOK-FINAL |
| #57 | #33 | Epic: ML and optimisation research track (EXP-001..003 and feature backlog) |
| #58 | #34 | Epic: Vertical slice, store page and demo (months 5–12) |
| #59 | #35 | Epic: Localization pipeline (zh-Hans, Korean, Japanese at launch) |
| #60 | #36 | Epic: Art practice and AI-assisted art (incl. O13 commissioned-art evaluation) |
| #61 | #37 | P2 onboarding: local Godot 4.7.2 setup and GUT (start date TBD) |
| #62 | #38 | UI: owner sign-off on layout brief v0 and its seven open questions |
| #63 | #39 | UI: wire placeholder art into card, enemy and background components |
| #64 | #40 | UI: complete card browser and settings screens per layout brief v0 |
| #65 | #41 | Art: AI-assisted art pass for cards and enemies (owner go required per model) |
| #142 | #42 | Epic: Personal ML image pipeline (architecture plan) |
| #143 | #43 | Pipeline: package skeleton, configs and sources.yaml loader |
| #144 | #44 | Pipeline §10.2: exact-tag age filter, allowlist, versioned deny list and regression fixture |
| #145 | #45 | Pipeline §10.4: per-character block list, seed, review rules and fixture |
| #146 | #46 | Pipeline §10.3: artist block list and style-probe config (off by default) |
| #147 | #47 | Control: named accounts, roles (owner, partner), bearer tokens and append-only audit log |
| #148 | #48 | Desk settings: Weights & Biases and Hugging Face upload switches, both off by default |
| #149 | #49 | Pipeline: storage tiering config, disk-usage guards and retention rules |
| #150 | #50 | Pipeline: GPU lease pool (inventory by UUID, exclusive leases, heartbeats, placement 2→5) |
| #151 | #51 | Pipeline: pin the enrich, embedding and trainer dependencies with source and sha256 |
| #152 | #52 | Dashboard: first-class Windows build in CI (Tauri and browser) |
| #153 | #53 | Control: job supervisor (SQLite job table, worker processes, cancel, interrupted state) |
| #154 | #54 | Pipeline §6.1.1: transient tag query model, presets and effective-query compiler |
| #155 | #55 | Pipeline: crawl adapters for Danbooru, Gelbooru and Rule 34 with pre-download filter |
| #156 | #56 | Pipeline: owner-folder import for the Character 1 identity set |
| #157 | #57 | Pipeline: enrich job (WD-EVA02 tags, captions, scorers, dedup, soft age flag) |
| #158 | #58 | Pipeline: catalog (SQLite schema, tag search, LanceDB embeddings, graph edges, dataset snapshots) |
| #159 | #59 | Desk: Crawl and Search screens with the shared query builder |
| #160 | #60 | Desk: Dataset stats screen and Curate extensions (adult review step, snapshot, trigger preview) |
| #161 | #61 | Training: 2-GPU DDP spike on pinned sd-scripts, run records, desk start/stop and live metrics |
| #162 | #62 | Eval v0: fixed prompt grid, same seeds across checkpoints, Eval screen, ledger acceptance |
| #163 | #63 | Pipeline §13: owner decisions for the architecture plan |
| #164 | #64 | Epic: Pipeline Phase 2 — remaining GPUs, sources, path-proxy, Tailscale, retention, MCP |
| #165 | #65 | Epic: Pipeline Phase 3 — workflow lab and Krita HITL |
| #166 | #66 | Epic: Pipeline Phase 4 — game assets, evaluation depth, other model families |

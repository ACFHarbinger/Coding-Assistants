# Thread D: Meta-economy math

Status: research, guidelines not rules. Nothing here is decided.

## Takeaways first

1. **Premium, no live-service: no inflation problem to design around.** Faucet and sink balance matters only for pacing the unlock curve, not for monetisation. Sources on sinks are mostly F2P (see section 1), so use them for vocabulary only.
2. **Options-only is the safest fit with the pillars.** The GDD pillar is a deterministic engine, and section 6 says harder runs should "change what you fight, not only the numbers". Power upgrades push the opposite way (see 3).
3. **Vertical power couples three things:** win rate, income and ascension. In the model, power raises the average player from 25% to about 36 to 39% wins. Then ascension must be rescaled, or it is trivial.
4. **Win-gated unlocks lock casuals out.** In the model, all-loss players never finish (Table C). A casual's spread is wide (Options-only p10 67h, p90 146h in Table B), driven by waiting for wins, not for points.
5. **Loss payout matters more than win payout for slow players.** Table D: moving loss pay from 10% to 60% of win pay cuts the average player's time by about half.
6. **Meta state must be in the replay header.** Even options change RNG draws if the card pool changes. Section 3 gives four options; recommended direction: freeze a canonical meta snapshot at run start.
7. **Replay-as-receipt:** compute payouts from the replay log, never from a client-reported number.
8. **The model's hours are arbitrary.** Cost scale 0.4 is a knob I set. Compare shapes, never quote the hours.

Slice note (run_structure sections 5.4 and 9): the recommended Month 4 slice has no currency and no shop. This thread concerns the full game.

---

## 1. Research: what the sources say

Source-type labels: **[dev interview]**, **[dev blog]**, **[analyst blog]**, **[talk page]**, **[video]**. "Fetched" means I read the page; "snippet only" means I saw only a search-result summary and could not open the body.

| Claim | Source | Type | Confidence |
|---|---|---|---|
| Metagame unlocks soften death for newcomers and help "competent" players become "good"; the author accepts "a slightly weakened core loop" over a player quitting. Does not discuss currency or grind. | [On Roguelikes and Metagames, Game Developer, May 2015](https://gamedeveloper.com/design/on-roguelikes-and-metagames) | opinion piece by Scott LaGrasta | Fetched |
| Hades' Mirror of Night makes the player stronger between runs; Hades director wanted no "game over" feel; Pact of Punishment was inspired by Slay the Spire's Ascension. | [Tom's Guide, Supergiant interview](https://www.tomsguide.com/features/hades-exclusive-interview-supergiant) | dev interview | Snippet only (body truncated on fetch) |
| Hades 2 director: "If you don't finish the run, it doesn't mean that you failed." | [GamesRadar](https://gamesradar.com/games/hades/hades-2-director-challenges-roguelike-convention-if-you-dont-finish-the-run-it-doesnt-mean-that-you-failed) | press, dev quote | Headline only |
| Dead Cells designer: "difficult, but not unfair"; "You need to know why it was your fault." The "power boosts" line is the journalist's. | [Game Informer, Dec 2018](https://www.gameinformer.com/interview/2018/12/30/dead-cells-designer-discusses-scrapped-ideas-roguelikes-and-the-potential-for) | dev interview | Fetched |
| "Variety, not power": unlocks widen options, power forces enemy scaling and makes run 1 and run 100 different games. Calls Slay the Spire strict. No developer sources cited; author unnamed. | [meta as variety not power](https://saschb2b.github.io/game-mechanics/concepts/meta-as-variety-not-power) | analyst blog | Fetched, weak provenance |
| Permanent upgrades can turn a skill challenge into "a grind where you just accumulate enough upgrades to win." | [bugnet.io](https://bugnet.io/blog/how-to-design-a-roguelite-meta-progression) | dev blog (generalist) | Fetched, one line only |
| Faucet and sink vocabulary; sinks stop inflation. Session overview only. | [GDC Vault: Economic Balancing and Improved Monetization Through Clever Sink Design](https://gdcvault.com/play/1020524/Economic-Balancing-and-Improved-Monetization) | talk page (F2P Summit 2014) | Overview only; F2P context |
| Slay the Spire 2 early access: Ascension 1 unlocks by clearing Act 3 with that character, each later level by a run at the current top level. Sources disagree on wording. | [PCGamesN](https://www.pcgamesn.com/slay-the-spire-2/ascension-levels) | press guide | Snippet only |
| Seeded RNG plus server-side replay can verify scores without trusting the client. | [DEV: server-authoritative validation](https://dev.to/gowtham_r_2002/dont-trust-the-score-building-server-authoritative-validation-for-a-prize-based-mobile-game-246i) | dev blog | Snippet only |

### What I could not find (gaps, do not fill with guesses)

- No primary GDC or postmortem source on roguelite **payout curves or time-to-full-unlock** for any named game.
- No official Red Hook source on the Darkest Dungeon **Hamlet** economy (heirlooms, gold, crests). Only forums and mods surfaced.
- No Mega Crit primary statement that Slay the Spire "rejected meta-power". The claim comes from an analyst blog.
- No source on Slay the Spire daily-climb validation.
- No source on a lighthouse-style single-currency base. The repo does not define "Tendrils+" or "Hamlet"; I treated them as the brief's labels.

### Design guidance, labelled as inference

- **Single vs multi currency [inference].** More currencies give more pacing levers (a rare currency can gate a tier) and more bookkeeping for the player. Hamlet's three-currency shape reached full unlock about 12% sooner than Tendrils+ in this model, only because I gave it more total income, not because of any structural effect. Do not read that as a finding.
- **Anti-grind [inference from sources above].** Pay on loss; keep the first unlocks cheap; avoid gating key unlocks on wins.
- **Catch-up [inference].** Not modelled. Candidates: loss pay scaled by depth reached, a "banked" bonus after N consecutive losses, cheaper tiers while far behind. All are untested.

---

## 2. The three shapes as modelled

| Shape | Currencies | Power | Win gates | Total cost (before 0.4 scale) |
|---|---|---|---|---|
| Tendrils+ | 1 (light) | 11 win-rate points total, over 7 sinks | ascension 1-3 (3 wins), 4-6 (8 wins), 3rd char (5 wins) | 10,850 |
| Hamlet | 3 (marks, favor, crests) | 14 points over 7 sinks | same gates | 8,420 marks, 54 favor, 36 crests |
| Options-only | 1 (points) | 0 | same gates | 5,600 |

All of it is invented. Payouts: Tendrils+ 100 on win and 35 on loss; Hamlet 90/30 marks plus favor and crests; Options-only 60/30. Loss pay is noisy at 0.5x to 1.5x.

---

## 3. Model output (copied from the run; assumptions, not facts)

Command: `python3 -I model/economy_model.py` (seed 1, 2000 players, cost scale 0.4). Assumptions are in [model/README.md](model/README.md).

## Table A: median runs / median hours to unlock (Monte Carlo)

2000 simulated players per cell, seed 1, cost scale 0.4. Cell = runs / hours. All inputs are assumptions.

### Tendrils+ (one currency, lighthouse base, mixed power and options)

| Tier | 2nd character | pair combos | ascension 1-3 | 3rd character | full unlock | final win rate |
|---|---|---|---|---|---|---|
| casual | 5 / 5h | 22 / 22h | 58 / 58h | 98 / 98h | 98 / 98h | 19% |
| average | 4 / 3h | 18 / 13h | 46 / 33h | 78 / 56h | 78 / 56h | 36% |
| strong | 3 / 2h | 13 / 7h | 34 / 19h | 58 / 32h | 58 / 32h | 66% |

### Hamlet (three currencies, building tiers, NPC recruitment)

| Tier | 2nd character | pair combos | ascension 1-3 | 3rd character | full unlock | final win rate |
|---|---|---|---|---|---|---|
| casual | 5 / 5h | 21 / 21h | 52 / 52h | 85 / 85h | 85 / 85h | 22% |
| average | 4 / 3h | 16 / 11h | 41 / 29h | 68 / 49h | 68 / 49h | 39% |
| strong | 3 / 2h | 12 / 7h | 30 / 17h | 50 / 28h | 50 / 28h | 69% |

### Options-only (StS-like: points buy unlocks, no power; ascension is win-gated)

| Tier | 2nd character | pair combos | ascension 1-3 | 3rd character | full unlock | final win rate |
|---|---|---|---|---|---|---|
| casual | 5 / 5h | 16 / 16h | 40 / 40h | 97 / 97h | 97 / 97h | 8% |
| average | 4 / 3h | 14 / 10h | 34 / 24h | 60 / 43h | 60 / 43h | 25% |
| strong | 3 / 2h | 11 / 6h | 27 / 15h | 49 / 27h | 49 / 27h | 55% |

## Table B: full-unlock spread, p10 / median / p90 hours

| Shape | Tier | p10 | median | p90 |
|---|---|---|---|---|
| Tendrils+ | casual | 90h | 97h | 105h |
| Tendrils+ | average | 51h | 56h | 61h |
| Tendrils+ | strong | 30h | 32h | 34h |
| Hamlet | casual | 79h | 85h | 92h |
| Hamlet | average | 44h | 49h | 53h |
| Hamlet | strong | 26h | 28h | 30h |
| Options-only | casual | 67h | 96h | 146h |
| Options-only | average | 40h | 43h | 46h |
| Options-only | strong | 26h | 27h | 29h |

## Table C: deterministic paths (every run won / every run lost)

Mean payouts, no noise, no power feedback on income. Runs to full unlock and hours at each tier's runs/hour.

| Shape | Path | Runs to char2 | Runs to full | casual h | average h | strong h |
|---|---|---|---|---|---|---|
| Tendrils+ | all wins | 2 | 44 | 44h | 31h | 24h |
| Tendrils+ | all losses | 6 | not reached (win-gated) | - | - | - |
| Hamlet | all wins | 2 | 38 | 38h | 27h | 21h |
| Hamlet | all losses | 5 | not reached (win-gated) | - | - | - |
| Options-only | all wins | 3 | 38 | 38h | 27h | 21h |
| Options-only | all losses | 5 | not reached (win-gated) | - | - | - |

## Table D: sensitivity, average tier, median hours to full unlock

Loss payout as a share of win payout (win payout held fixed); Tendrils+ and Options-only shown.

| Loss/win payout ratio | Tendrils+ | Options-only |
|---|---|---|
| 0.10 | 81h | 83h |
| 0.35 | 56h | 52h |
| 0.60 | 43h | 39h |
| 1.00 | 31h | 27h |

Total sink cost and total win-rate power (assumed): {'Tendrils+': {'light': 10850, 'power_total': 0.11}, 'Hamlet': {'marks': 8420, 'favor': 54, 'crests': 36, 'power_total': 0.13999999999999999}, 'Options-only': {'pts': 5600, 'power_total': 0.0}}

### How to read the tables

- **Table A**: "median runs / median hours". Full unlock equals the 3rd character in every shape because it is the last item in each queue.
- **Win rate rises with power**: average tier ends at 36% (Tendrils+), 39% (Hamlet) vs 25% (Options-only). That is the vertical-power effect on balance, and it is built in by my assumption of 0.01 to 0.03 per sink.
- **Table C** is the all-wins and all-losses path: nobody finishes on losses alone because I put win gates in all three shapes. Remove the gates and the loss path finishes; that is a design lever, not a result.
- **Table D** note: Options-only base loss ratio is 0.5 in Tables A to C, so its 0.35 row differs from Table A.
- Hours here are short next to common "100h" lore only because I scaled costs down. Re-run with `--cost-scale 1.0` to see the long tail.

### What the model cannot tell us

Skill growth (strong players improve; casuals rarely do), quitting behaviour, whether anyone enjoys the unlock cadence, and how much an average player values each unlock. Those need playtests and telemetry (the roadmap already plans JSONL telemetry).

---

## 4. Meta state and the deterministic engine

The engine is seeded, `step(state, action)` is pure, and replays are byte-identical across machines (roadmap G2). Meta state is hidden input unless captured.

### Core problems

| Problem | Why it bites | 
|---|---|
| Unlocked card pool changes reward rolls | Same seed plus different pool equals a different run, even in Options-only. |
| Power upgrades change initial state | Same seed plus different upgrades equals a different run. |
| Economy rebalances | If a replay stores "bought Forge II" and Forge II is later changed, old replays break or silently differ. |
| Currency payout | If the client reports it, it is forgeable. |

### Options (not decisions)

| Option | Idea | Pros | Cons |
|---|---|---|---|
| A. Frozen snapshot in replay header (suggested direction) | At run start, write a canonical sorted list of unlocked ids and applied effects, plus ruleset version and content hash, into the replay header. The run reads only the snapshot. | Replay is self-contained; works for options and power; rebalances never break old replays (effects stored, not purchases). | Larger header; effect schema must be versioned. |
| B. Options-only: header carries pool hash only | Meta never alters state, only which content exists. Header stores the unlocked-pool id list. | Smallest; fits "no power". | Breaks if power is added later; still needs the pool list. |
| C. Meta as logged turn-0 actions | Convert meta effects into explicit start-of-run actions in the log. | Engine stays pure and unaware of meta; replay is the only input. | Every new meta feature needs an action type. |
| D. Separate RNG streams per purpose | Map, rewards, combat and events each have their own seeded stream, seeded from the run seed. | An unlock changes reward contents but not the map; easier to compare runs. | Does not remove the need for A, B or C; extra engine work. |

Combining D with A or C is plausible. This is an inference, not a tested result.

### Versioning

- Replay header carries: engine version, ruleset/content hash, meta-snapshot schema version, seed.
- Profile (meta save) carries its own schema version and a migration chain.
- Rule of thumb [inference]: store effects, not purchase names, in replays.
- Replay compatibility policy is open: reject old replays, or ship old rule versions beside new ones.

### Cheat-resistance

- Single-player premium game: low stakes, so local save tampering is a player choice. Obfuscation only deters casual edits [inference].
- Leaderboards or dailies are the real exposure. Seeded replay plus server-side re-simulation is a documented pattern ([DEV post above](https://dev.to/gowtham_r_2002/dont-trust-the-score-building-server-authoritative-validation-for-a-prize-based-mobile-game-246i), snippet only). The headless `rp_sim` runs at least 1,000 games per minute per the roadmap's G2 target, so verification looks cheap [unverified until G2 passes].
- Currency should be derived from the replay (**replay as receipt**), not trusted from the client.

### Saves

- Keep **profile** (meta) and **run** (in-progress snapshot) separate.
- Profile unlock sets are monotonic (union-merge on cloud conflict); currency is the conflict case, so a ledger of earn and spend events merges better than a balance [inference].
- Atomic writes, backups, and a schema version in both files.

### Daily and seeded runs

- A daily needs the same starting state for everyone. Options: fixed canonical loadout (cleanest), "everything unlocked", or "your profile" (unfair for ranking, fine for casual share-a-seed).
- Pure-options metas make this easy; power metas force a "meta-free" mode, which then needs its own balance.
- Note: I found no source on how Slay the Spire validates its daily; the only source (an analyst blog) says same character, seed and modifiers for all.

### Simulation and balance

- `rp_sim` needs fixture profiles (empty, mid, full) so balance runs state which meta level they assume. Otherwise balance numbers are unreproducible.

---

## 5. Horizontal vs vertical and ascension (summary)

| | Options-only | Small capped power | Large power |
|---|---|---|---|
| Win rate drift | none | modest (model: +11 to +14 points) | large |
| Balance burden | one baseline | baseline moves; ascension must follow | two baselines or heavy scaling |
| Fit with GDD section 6 | strong | partial | weak |
| Replay and daily complexity | low | medium | high |
| Player feel of progress | via content only | via content and strength | strongest |
| Risk | long-term "nothing changes" for casuals | players feel forced to grind | trivialises early content |

Hades uses power and a Heat-style difficulty ladder; Slay the Spire uses neither power nor stat meta (per an analyst blog, not a developer). Both are commercially strong; the sources do not say which choice caused that.

---

## 6. Open questions for the owner

1. Is any meta power wanted at all, or is the relationship meter (GDD 3.1) the only persistent growth?
2. Should key unlocks (characters, pair combos) ever be win-gated?
3. Is a meta-free daily wanted?
4. Is any leaderboard planned? It changes how much cheat-resistance is worth.
5. Run-only Conservatory marks (run_structure 5.4) and a meta currency can coexist; do they share a name?

## 7. Unverified claims

- Every row marked "snippet only" or "headline only" above.
- That Mega Crit chose zero meta-power by design (analyst claim).
- That `rp_sim` verification is cheap (roadmap target, not measured).
- All model numbers.

# Cross-check: Thread D (economy math) and Thread F (Rogue Play fit)

Status: review note. Thread files were not edited. Date of check: 2026-11-24.
Verdicts: CONFIRMED, PARTLY, REFUTED, UNVERIFIABLE.

Method notes:
- D model: ran `python3 -I model/economy_model.py` twice (defaults). Output is deterministic and every pasted table (A, B, C, D and the totals line) is byte-identical to a fresh run. I also recomputed sink totals, Table C, and several Table A/B cells by hand from the script.
- D sources: WebFetch was available and used for 9 pages (list below).
- F: opened the cited docs and checked sections and quotes (35 claims below, including all 14 gaps and the Thalassa and Verity claims against `docs/design/bibles/lore_bible.md`).

---

## 1. Thread D: model and arithmetic

| # | Claim (D) | Location | Verdict | Evidence |
|---|---|---|---|---|
| D1 | Pasted Tables A to D match a fresh run | D section 3 | CONFIRMED | `diff` of pasted block vs run output: identical; two runs identical (seed fixed). |
| D2 | Total sink cost: Tendrils+ 10,850; Hamlet 8,420 marks / 54 favor / 36 crests; Options 5,600 | D section 2 | CONFIRMED | Hand-summed from `sinks` lists; matches the script's own totals line. |
| D3 | Win gates: asc 1-3 needs 3 wins, 4-6 needs 8, 3rd char 5 | D section 2 | PARTLY | Values are in the script. But the queue is strict and "Beacon II / Ascension 4-6" (8 wins) sits before the 3rd character, so the effective gate on full unlock is 8 wins, and the "5 wins" gate never binds. Not stated in D or the README. |
| D4 | Power: "11 win-rate points over 7 sinks" (Tendrils+), "14 points over 7 sinks" (Hamlet) | D section 2 | REFUTED (detail) | Totals 0.11 and 0.14 are right, but each shape has 6 sinks with power (Tendrils+: 0.02,0.02,0.02,0.02,0.01,0.02; Hamlet: 0.02,0.02,0.03,0.01,0.03,0.03), not 7. |
| D5 | Final win rates 36/39/25 (avg), 19/22/8 (casual), 66/69/55 (strong) | Tables A, takeaway 3 | CONFIRMED | Equals base_win + power_total (0.25+0.11 etc.). Circular by construction, as D itself says. |
| D6 | Table C all-wins runs 44 / 38 / 38 | Table C | CONFIRMED | 4340/100 = 43.4 -> 44; 3368/90 = 37.4 -> 38; 2240/60 = 37.3 -> 38. All-loss char2 runs 6/5/5 also reproduce by hand. |
| D7 | "All-loss players never finish (Table C)" | takeaway 4 | PARTLY | True, but it is a direct consequence of the win gates D chose, not a model result. D says so in "How to read", but the takeaway reads as a finding. |
| D8 | Casual spread wide for Options-only (p10 67h, p90 146h) "driven by waiting for wins, not points" | takeaway 4, Table B | CONFIRMED (arithmetic) | Table B reproduces. Casual win rate 8% with 8 wins needed gives about 100 expected runs vs about 69 runs of money (2240 / mean 32.4 per run), so the win gate binds. Tendrils+ casual is narrow because power raises the win rate. The model does not decompose this; my check is back-of-envelope. |
| D9 | "Loss payout matters more than win payout for slow players" | takeaway 5 | PARTLY | Table D varies only the loss share; win payout is held fixed, so "more than" is never tested. Also Table D is the average tier, not slow/casual players. The "about half" figure holds (Tendrils+ 81h -> 43h = -47%; Options 83h -> 39h = -53%, for ratio 0.10 -> 0.60). |
| D10 | Hamlet reaches full unlock about 12% sooner than Tendrils+ "only because I gave it more total income" | section 1 inference | REFUTED (mechanism) | 12% is right (49 vs 56h average; 85 vs 97 casual). But Hamlet has lower per-run income (90/30 vs 100/35). It is faster because its main-currency cost is 22% lower (8,420 vs 10,850), per-win payout ratio is 93.6 vs 108.5 runs-of-income, and it has 14 vs 11 power points. Extra favor/crests are costs and gates, not extra income. The caveat "not a structural finding" stands. |
| D11 | Table D: Options-only base loss ratio is 0.5 so its 0.35 row differs from Table A | Table D note | CONFIRMED | Options payout 60/30 = 0.5; Table A 43h vs Table D 0.35 row 52h. Tendrils+ 0.35 row (56h) equals Table A. |
| D12 | "Hours are arbitrary; cost scale 0.4 is a knob" | takeaway 8 | CONFIRMED | `COST_SCALE = 0.4` in script, labelled assumption. |
| D13 | Assumptions all flagged | README | PARTLY | Flagged: tiers, win cap, payouts, noise, rare drops, sink costs and order, power, scale, gates, behaviour. Not flagged: win payout has no noise while loss has; wins gates count lifetime wins from run 1; favor on loss is 1 with 0.5-1.5x noise; `MAX_RUNS=3000` cutoff; all-win/all-loss paths use mean payouts and ignore power; the strict-queue effect in D3. |
| D14 | Model "cannot tell us" list | D section 3 | CONFIRMED | Matches README "Not modelled". |

## 2. Thread D: repo claims

| # | Claim | Location | Verdict | Evidence |
|---|---|---|---|---|
| D15 | GDD pillar is a deterministic engine | takeaway 2 | CONFIRMED | `game_design_document.md` section 2, pillar 4 "Deterministic simulation". |
| D16 | GDD section 6: harder runs "change what you fight, not only the numbers" | takeaway 2 | CONFIRMED | GDD section 6 Goal: "Harder runs change what you fight, not only the numbers (unlike Slay the Spire's stat-scaling ascension)". |
| D17 | Slice has no currency and no shop (run_structure 5.4, 9) | slice note | CONFIRMED | run_structure 5.4 option 2 "No shop and no currency in the Month 4 slice"; section 9 recommends option 1 (no shop). |
| D18 | Byte-identical replays (roadmap G2); `rp_sim` at least 1,000 games/min; "[unverified until G2 passes]" | section 4 | PARTLY | Target text is correct (ROADMAP Gate G2). But ROADMAP G2 already records measurements of 690,450-709,369 games/min (P-A) and 400,000-447,000 (P-B), with only second-machine replay verification pending. The "unverified" tag is stale for speed. |
| D19 | Run-only Conservatory marks (run_structure 5.4); relationship meter GDD 3.1 | section 6 | CONFIRMED | Both present as cited. |
| D20 | "Premium, no live-service" | takeaway 1 | PARTLY | production_roadmap section 3 speaks of a "first paid release" on Steam; no repo doc states "no live service". Reasonable inference, stated as fact. |

## 3. Thread D: external sources (9 fetched; 6 required)

| # | Source and claim | Verdict | Evidence |
|---|---|---|---|
| S1 | Game Developer, "On Roguelikes and Metagames" (Scott LaGrasta, 28 May 2015) | CONFIRMED | Fetched. Quotes: metagame "softens the blow of death"; unlocks move "competent" to "good" players; "a slightly weakened core loop is preferable to a player disengaging". No currency or grind content, as D says. Minor: "softens the blow of death" is credited to the metagame in general, D attributes it to unlocks. |
| S2 | Game Informer, Dead Cells designer (Dec 2018) | CONFIRMED | Fetched. Benard: "something difficult, but not unfair"; "know why it was your fault". "Power boosts" is in the journalist's intro (Andrew Reiner), as D notes. |
| S3 | saschb2b "meta as variety not power" | CONFIRMED | Fetched. "unlocks more options, not more strength"; power forces enemy scaling ("difficulty drift"); "Spire is strict"; no byline; Mega Crit stance only paraphrased "from interviews". D's provenance warning is accurate. |
| S4 | bugnet.io roguelite meta-progression | CONFIRMED | Fetched. Sentence "turning a skill challenge into a grind where you just accumulate enough upgrades to win" present. Byline Marcus Vale (listed as a reliability engineer), 3 June 2026. D left the author unnamed; fine, but "dev blog (generalist)" is generous. |
| S5 | GDC Vault sink-design talk, F2P Summit 2014 | PARTLY | Fetched. Talk exists (speaker Vili Lehdonvirta, GDC 2014, F2P track). The abstract mentions sinks (6 currency sinks, 11 item sinks, spreadsheet simulation) but not "faucets" or "inflation"; D's "faucet and sink vocabulary; sinks stop inflation" goes beyond the abstract. Speaker not named in D. |
| S6 | PCGamesN StS2 Ascension unlock | PARTLY | Fetched. Page says "Upon completing the game for the first time, you unlock Ascension levels", per character in single player, and in co-op the next level for all five characters. It does not give D's "Ascension 1 by clearing Act 3 ... each later level by a run at the current top level". D flagged "sources disagree" and "snippet only", which is the right caution, but the specific wording attributed to this page is not on it. |
| S7 | GamesRadar, Hades 2 director quote | PARTLY | Fetched. Headline contains the quote and attributes it to the Hades 2 director; body truncated, no name or context. D's "headline only" label is accurate. |
| S8 | DEV.to server-authoritative validation | CONFIRMED | Fetched. "the game client is an input device, not an authority"; same seed reproduces the world; server recomputes the score. D labelled it snippet only; it is now fully confirmed. Note: it is a prize-based mobile game post, not a roguelike. |
| S9 | Tom's Guide Supergiant interview (Mirror of Night, no game-over, Pact inspired by Ascension) | UNVERIFIABLE | Fetched but body truncated by the site; only the headline is visible. D already labels it snippet only, so this is a kept caveat, not an error. |

## 4. Thread F: repo claims

Paths are relative to the repo root. "lore" = `docs/design/bibles/lore_bible.md`.

| # | Claim (F) | Location in F | Verdict | Evidence |
|---|---|---|---|---|
| F1 | GDD section 2 lists only pillars 1 and 4; section 1 ends at "two hooks:" | sec 2, gap 1 | CONFIRMED | GDD: pillars numbered 1 and 4 only; section 1 ends "Tactical card combat with two hooks:". |
| F2 | GDD 3.1: one relationship meter per pair, persistent, thresholds unlock combos and scenes; full meter plus side-quest unlocks strongest combos | sec 2 | CONFIRMED | GDD 3.1, text matches. |
| F3 | character_2 section 2.3 quotes: "persistent across runs (meta-progression), never reset by a lost run", "Nothing fills it in a solo run", "a per-pair integer in the save profile" | sec 1, 2 | CONFIRMED | character_2_brief lines 61, 62, 70, verbatim. |
| F4 | Thresholds Acquainted / Tolerated / Leaned on / Full-gated; touch scenes at 2 and 3, guilt scene at 4 | sec 4 | CONFIRMED | character_2_brief threshold list 1-4; guilt scene at the full gated tier. |
| F5 | run_structure 5.4: option 1 "Conservatory marks (salon script) as a run-only currency"; option 2 no shop and no currency, recommended for slice; prices [H] | sec 2, 5 | CONFIRMED | run_structure 5.4 lines 185-188. |
| F6 | run_structure section 6 last paragraph: "Relationship meters ... persistent across runs" | sec 2 | CONFIRMED | run_structure line 217, wording "different layer ... persistent across runs". |
| F7 | Rest node: heal one third [H]; proposal adds Smith or Train; no story seat except the Thalassa field note | sec 2, gap 7 | CONFIRMED | run_structure section 4 option 2 "Heal one third, Smith, or Train"; section 7 field note. |
| F8 | GDD section 4 tiers T0/T1/T2 and "Every asset carries a tier tag" | sec 2, 6 | CONFIRMED | GDD section 4 verbatim. |
| F9 | GDD section 6 duos: Nyxara with Thalassa, Vaelen with Aster; tiers TBD | sec 2 | CONFIRMED | GDD section 6 Pairings and "TBD". |
| F10 | ROADMAP D9: 36 characters, 8 core in two squads of ~4, 28 templated, deep content is "6 pairs inside each squad", no Early Access | sec 2, 9 | CONFIRMED | ROADMAP D9 line 32 and scope table line 13. |
| F11 | ROADMAP section 9 footer: 20-25 h/week | sec 1, 9 | CONFIRMED | ROADMAP line 256 ("Calendar estimates assume 20-25 h/week") under section 9. |
| F12 | Month 4 = hook pair 4, `HOOK-FINAL.md`, slice plan, hot-seat test; slice months 5-8; demo months 9-12 | sec 8 | CONFIRMED | ROADMAP section 9 table; production_roadmap section 3. |
| F13 | rules-v0 section 9: SplitMix64, "one seed replays the whole run"; rng.hpp "each subsystem owns its own stream; do not share" | sec 7 | CONFIRMED | `game/docs/rules-v0.md` section 9 (line 253); `game/src/cpp/rules_core/rng.hpp` line 7. |
| F14 | Ship of Fools appears only in `enemy_design.md` header, as a run-loop model; Tendrils, Fallout 4, Riftbreaker nowhere (also gap 14) | sec 2, gap 14 | CONFIRMED | Grep outside the meta-economy folder: "Ship of Fools" only in `docs/design/enemy_design.md`; no "Riftbreaker" or "Fallout 4" anywhere; "Tendrils" capitalised appears nowhere (lowercase "tendril" hits are Thalassa's anatomy in art docs, not a hub). |
| F15 | Gap 2: ROADMAP has no section 3, but D4, "(§3)" in the tier row, and O1/O11/O14 point to it | gap 2 | CONFIRMED | ROADMAP headings jump from 2 to 4; D4 "Superseded by §3"; O1/O11/O14 "superseded by §3". |
| F16 | Gap 3: run_structure section 3 says shop and event are "not designed"; `act_1_map.json` has `event` and `shop` | gap 3, sec 8 | CONFIRMED | run_structure lines 84, 86; the map JSON node kinds include battle, boss, elite, event, rest, shop. |
| F17 | Gap 4: owner decision (explicit in base game) vs T1 base + T2 DLC; character_2 line 4 "Tier T1 in the base game"; GDD 4 silent on where T2 ships | gap 4, sec 6 | CONFIRMED | run_structure header (2026-11-12); production_roadmap section 3; steam-adult-dlc-research Recommendation; character_2 line 4; GDD section 4. |
| F18 | Steam research quotes: "T1 Steam base game plus a separate T2 Steam DLC, with T2 assets kept out of the base depot"; disclosure "even if that content is locked"; self-described guideline; DLC unavailable in China, Germany, Saudi Arabia | sec 6 | CONFIRMED | `docs/planning/steam-adult-dlc-research.md` lines 7, 24, 38, 108. Path resolves from the thread's relative link. |
| F19 | video-assets-roadmap: items 33-34 (six pilot takes rejected), item 8 "rigs by default ... a few video clips", P0-3 clip tier follows its source still, P1-A2 tier questions to Kimi and Mistral | sec 6 | PARTLY | Items 8, 33, 34 and the P0-3 rule (item 27) are there. "Tier questions to Kimi and Mistral" is in the file's lane header and items 3 and 14, not in the P1-A2 section itself. Minor mis-pointer. |
| F20 | Gap 5: no fiction for why defeated bosses return each run; lore section 8 says Thalassa "not returning" yet she is fought every run | gap 5 | CONFIRMED | lore section 8 item 8 ("remade and not returning"); no returning-boss fiction found in lore, run_structure or enemy_bible. |
| F21 | Gap 6: "camp" defined nowhere; only "a per-pair integer in the save profile" | gap 6 | CONFIRMED | Whole-word "camp" appears only in character_2 section 2.3 idles line; no definition or profile schema in design docs or rules-v0. |
| F22 | Gap 7: pair scenes at rest nodes but rests have no story function except Thalassa note | gap 7 | CONFIRMED | character_3 section 10.1 "on a rest node"; run_structure section 4. |
| F23 | Gap 8: lore section 7 pair table omits Sabine-Seraphine "Marginalia"; D9 "6 pairs" vs 4 written | gap 8 | CONFIRMED | lore section 7 table lists three pairs (C+Scarlett, C+Sabine, Scarlett+Sabine); Marginalia is in character_3 section 10.3 and character_4 section 5 only. Four pairs total. |
| F24 | Gap 9: roster 36 (D9, GDD 5) vs 3-5 first paid release / 4-6 at 1.0 (production_roadmap 3, ROSTER-COOP-001); ROSTER-COOP-001 says roster size is "superseded by D9" | gap 9 | PARTLY | The 3-5 and 4-6 figures are in both files and GDD 5 says 36. But the words "superseded by D9" are in ROADMAP D6, not in ROSTER-COOP-001, which carries no such banner. That makes the contradiction slightly worse than F states. |
| F25 | Gap 10: run_structure section 9 is titled Month 4, production_roadmap builds in months 5-8, ROADMAP puts only the plan in month 4 | gap 10 | CONFIRMED | Headings and tables as cited. |
| F26 | Gap 11: profile snapshot in replays undefined; relationship-gated cards already break seed-only replay | gap 11 | CONFIRMED | character_2 section 2.3 `relationship >= n` on combo cards; no replay-header spec in rules-v0 section 9. The consequence is F's inference, reasonable. |
| F27 | Gap 12: AI partner fill left open | gap 12 | CONFIRMED | character_2 line 70 "If a solo run ever carries an AI partner or relay character, it fills there too." |
| F28 | Gap 13: Verity's affiliation "proposal, not canon" | gap 13 | CONFIRMED | lore section 6.4: "Proposal, not canon: Conservatory-affiliated, a quiet reagent supplier to Vaelen, not a member." |
| F29 | Every character is 18-60 (run_structure header, owner 2026-11-13); relationships "willing and consensual" (lore section 2) | sec 3 | CONFIRMED | run_structure header: "Owner, 2026-11-13 (age range): every character, enemies included, is 18-60"; lore section 2 "relationships written as willing and consensual". |
| F30 | Ages: Charlotte 28 (lore 5.1), Sabine 24 (5.3), Seraphine 25 (5.4), Verity 40, Prelate 33, Bailiff 31, Circlet Guard 33/25/23/22 | sec 3 | CONFIRMED | lore sections 5.1, 5.3, 5.4, 6.2a, 6.4; Bailiff 31 in enemy_bible section 5.0. |
| F31 | Thalassa: "remade and not returning" (lore section 8 item 8) | takeaway 3, sec 3.2 | CONFIRMED | Lore section 8 item 8: "Thalassa appears as the boss, remade and not returning". Note the sentence answers Scarlett's "until she comes back" (she is not returning to the squad). |
| F32 | Thalassa "a boss and not a kept trophy" (6.1) | takeaway 3 | CONFIRMED | Lore 6.1 "A match for the twins": "which is why she is a boss and not a kept trophy". Context is her strength, not a prohibition on a hub role. |
| F33 | Thalassa stays "because she wants to, never as coerced" (6.1) | takeaway 3 | CONFIRMED | Lore 6.1 "Why she stayed": "Write her as someone who stays because she wants to, never as coerced". But this is about staying with Nyxara. It supports "not a base resident" (her loyalty is to Nyxara; lore 2 "willing devotion"), yet it is a stronger argument against "captive trophy at the base" than against "visitor". F's conclusion "cannot be a base resident" is a reasonable inference, labelled partly canon. |
| F34 | Verity (40), Aster (Conservatory employee, Vaelen collaboration, "will do anything for knowledge"), Prelate (Nyx's pet, spies, envious of Thalassa), Michiko/Izumi/Tsuki, twins | sec 3.2 | CONFIRMED | Lore 6.2, 6.3, 6.4. Prelate "reports" to Nyx via her spy condition; "envious that Thalassa is the favourite". |
| F35 | Circlet Guard "unit's warmth", rotates with Aster at stage 2 | sec 3.2 | CONFIRMED | Lore 6.2a. Note: lieutenants are described as "both willing and bound", relevant if cast as free trainers. |
| F36 | Constructs (Sparring Mannequin, Chime-Heart Bell, Ember-Retort Still) are "exam apparatus (lore section 3.2)" | sec 3.2 | PARTLY | The names are the stage-1 mob order in enemy_bible section 2 (and lore 3.1 "clockwork sparring constructs"). Lore 3.2 calls the stage-2 Gallery machines "exam apparatus". Wrong section number and slightly different stage. |
| F37 | run_structure section 9 and section 10 row 8: no shop, currency, potions in slice | takeaway 6, sec 8 | PARTLY | Row 8 says "No shop, no Verity required, no stages 2-3"; potions and currency deferral is in section 10 row 4 and 5.4. Needs the second cite. |
| F38 | Slice-vs-spec: ROSTER-COOP-001 "staging 4" = co-op lockstep | sec 7 | PARTLY | Staging 4 is online co-op (stretch goal), not local co-op. F's table row says "Two players, two profiles; lockstep" without saying which mode. |
| F39 | lore section 4.1 "squad exists, home undefined" | sec 10 Layout A | CONFIRMED | Lore 4.1 is an inferred grouping with no home; Scarlett "is not a prior member". |
| F40 | Dated claim in F header: `meta-economy/` was empty at start | header | UNVERIFIABLE | Cannot verify historical state; folder now holds the thread files. |

## 5. Required corrections (for owners of D and F; not applied here)

Thread D
1. Section 2 table: power over "6 sinks" not 7 (both Tendrils+ and Hamlet).
2. Section 1 inference on Hamlet: replace "more total income" with the real driver (22% lower main-currency cost plus 14 vs 11 power points; per-run income is actually lower).
3. Takeaway 5: say "average player" and that only loss payout was varied; drop "more than win payout" or run a win-payout sweep.
4. Takeaway 4 / section 2: state that the 3rd-character gate (5 wins) never binds because it queues behind Ascension 4-6 (8 wins), so full unlock effectively needs 8 wins; add to README assumptions along with the unflagged items in D13.
5. Section 4 cheat-resistance: replace "[unverified until G2 passes]" with the measured 400k-700k games/min in ROADMAP G2 (second-machine replay still pending).
6. Source table: PCGamesN row (page says "completing the game for the first time", per character; not the Act 3 wording), GDC row (abstract has sinks, no faucets or inflation; speaker Lehdonvirta), and DEV.to is now fully fetched (can be re-labelled Fetched).
7. Takeaway 1: cite the "paid release" line in production_roadmap section 3, or label "no live service" as an assumption.

Thread F
1. Gap 9: the "superseded by D9" note is in ROADMAP D6, not in ROSTER-COOP-001; note the decision record itself still shows 3-5 and 4-6 with no banner.
2. Section 3.2 constructs row: cite enemy_bible section 2 / lore 3.1 (stage 1), not lore 3.2.
3. Section 6 item 4: cite the video-assets-roadmap lane header and items 3, 14 for the Kimi/Mistral routing instead of P1-A2.
4. Takeaway 6 and section 8: add run_structure section 10 row 4 for the no-currency, no-potion deferral.
5. Section 7 co-op row: say ROSTER-COOP-001 staging 4 is online co-op (stretch), and local co-op is staging for the demo.
6. Thalassa row: keep the conclusion, but note lore 6.1 forbids "coerced/kept" framing and lore 8 item 8 is about not returning to the squad; the argument is by inference, not an explicit "cannot be at a base" rule.

## 6. Kept disagreements and cautions

- D's own recommendation (options-only as safest) and F's Layout A/B (hubs with some `M`-bought upgrades and small starting-HP tweaks) are not in conflict on the engine side, but they differ on power: F's Layout A lists "starting-HP tweak" and relic loadouts, which D's model treats as vertical power (+11 to +14 win-rate points and an ascension rescale). The two threads should be reconciled by the owner; neither is wrong.
- D calls the model's Hamlet-vs-Tendrils gap meaningless; I agree, and extend it: with the corrected mechanism it is an artifact of cost tuning, so the 12% figure should not appear anywhere outside the caveat.
- F says the base "is new design, not a fix to a documented gap, except pair-scene venue". I agree. I would add that gap 4 (explicit tier shipping) and gap 11 (snapshot) are the higher-risk ones for any base work, since both gate asset and replay formats.
- D's recommended "frozen snapshot in replay header" (option A) and F's "profile snapshot with relationship integers" are the same idea; either thread can be the owner of the spec. Nothing in the repo yet defines it.
- Not checked: lore section 8 beyond item 8 and lore section 11.1 beyond the age list, art docs for tier tags, and any enemy_bible visual details. No filter or deny-list files were opened.

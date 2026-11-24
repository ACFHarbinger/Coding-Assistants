# Errata: corrections from the cross-checks (apply before quoting any thread file)

Status: research, guidelines not rules. Nothing here is decided.

Source: `crosscheck-thread-a.md`, `crosscheck-threads-b-c.md`, `crosscheck-threads-d-f.md` (three cross-check passes, 2026-11-24; WebFetch returns a summary of each page, so quote checks on very long pages are not fully strict). The thread files are left as written; this list overrides them. Claude (Fernandes's) did not edit the researchers' conclusions.

## Thread A (roguelites): 30 confirmed, 7 partly, 3 refuted, 3 unverifiable of 43 checked
- **Brotato** Danger levels are NOT cumulative: each percentage is the total for that level.
- **Dead Cells:** the "40 cells from Hand of the King bonus" is wrong (they go into a Residual Cells bag). "Cells bank at section end" has no support on the cited pages: treat takeaway 6 and guideline G6 as **unverified** for Dead Cells (Hollow Knight's Shade and Loop Hero's 70%/40% loss stand).
- **Hades Mirror:** upgrades "can be rescinded", not "refundable"; the Source Gaming piece is an editorial column, not a review.
- **Drop** the "We need new stuff!" inference (takeaway 8). **Do not call 18,600 Darkness a hard number** (it depends on which of five listed costs is summed); 65 Keys is fine.
- **Cult of the Lamb:** the Game Informer quote is paraphrased and "very replayable" is GameSpot.
- **Pacing:** takeaway 10 is too strong: One More Game gives Ship of Fools runs as 5-10 minutes; LessWrong says full Across the Obelisk runs "take hours". Still no verified hours-to-full-unlock for any title.
- **Overreach:** "most resented / most praised" rests on one or two games each; "difficulty ladders as end-game sink" is interpretation, not a source statement; "Supergiant house style" generalises from Hades II alone.

## Threads B and C: 31 confirmed, 11 partly, 0 refuted, 4 unverifiable of 46 checked
- All numbers checked held (Fallout 4 settler caps and vendor perk ranks, Darkest Dungeon heirloom totals, Against the Storm citadel rule, Blue Archive cooldowns, Genshin caps, Arknights, PGR, ZZZ, FGO).
- **Misquotes in B** (points hold, quote marks do not): "mainly cosmetic" (Hades), "only minor effects" (DAI), "slow and tedious" (ME2), "can become repetitive" (Spiritfarer), "work only during daylight" (Frostpunk), "could deter casual players" (ONI). Read them as paraphrase.
- **Thread C Hades claim** cites a Hades II review that does not mention Mirror of Night or "about a hundred hours": unsupported as sourced; drop it.
- Fire Emblem Engage (Game Rant) URL returns 404; Persona 5 Royal "two activities per day" not found: both unverified. Ys VIII complaint is about the Dana dream sequences, not "lure of new areas".
- Blue Archive cafe cores are limited (5 obtainable per the cited May 2024 guide), not "drop from specific stages": confidence M, not H.
- Darkest Dungeon with-DLC totals are flagged out of date by the wiki; only some town events can be reduced.
- Fallout 4 population can reach 43 with items (omitted). Supply-line perk disagreement kept: fallout.wiki says Local Leader, Gamepressure says Mayor rank 1; the checker thinks the first is right, not verified in-game.
- **Minors rule (adopted):** mechanics only for casts that include minors; relationship scenes unlock only for adult-coded characters (consistent with `run_structure.md`: every character is 18-60). "Headpat" is written as "interaction".

## Threads D and F
- **D model tables** all match a fresh deterministic run of `model/economy_model.py`. **D wording errors:** Hamlet is faster (about 12%) because its main-currency cost is 22% lower and it has 14 vs 11 power points, NOT because it has more income (its per-run payout is lower, 90/30 vs 100/35). Each shape has 6 power sinks, not 7 (totals 0.11 and 0.14 right). The 5-wins gate for the third character never binds (it sits behind Ascension 4-6, which needs 8 wins). Takeaway 5 ("loss payout matters more than win payout") only varied loss payout for the average tier. The G2 speed is already recorded in ROADMAP (about 400k-700k games/min); only the second-machine replay check is pending. The PCGamesN row says unlocks come "upon completing the game for the first time" per character, not D's Act 3 wording; the GDC abstract mentions sinks but not faucets or inflation. Tom's Guide row stays snippet-only.
- **F (40 claims):** 31 confirmed, 8 partly, 1 unverifiable. The 14 doc gaps hold (13 confirmed; gap 9 is worse than stated: the "superseded by D9" note is in ROADMAP D6, and `ROSTER-COOP-001.md` has no banner). Thalassa as a non-resident is F's inference from lore quotes, not an explicit rule. Minor citation fixes: constructs belong to stage 1 (enemy_bible §2 or lore §3.1, not §3.2); Kimi/Mistral routing is in the file's lane header, not P1-A2; the no-potion deferral also needs run_structure §10 row 4; staging 4 in `ROSTER-COOP-001.md` is online co-op, not local.
- **Kept disagreement D vs F:** F's Layout A includes starting-HP tweaks and relic loadouts, which D's model counts as vertical power (+11 to +14 win-rate points; ascension then needs rescaling). The owner has to pick one reading (open question Q2 in `final.md`).

# Meta-progression economy and home base: options for the owner

**Status: research, guidelines not rules. Nothing here is decided.**

Author: Claude (Fernandes's), 2026-11-24. Brief: `.agent/prompts/research/claude-meta-economy-research.md`. Corrections from the three cross-checks are in `errata.md` and override the thread files. Every number marked [model] comes from an invented-assumption model, so compare shapes, never quote hours.

## 1. Executive summary

- **73 titles surveyed** across roguelites (A), base and hub builders (B) and anime/gacha home systems (C): `survey-index.md`. Patterns distilled in `thread-e-pattern-catalog.md`. Math in `thread-d-economy-math.md`. Fit with our docs in `thread-f-rogue-play-fit.md`.
- **Our docs have no base, hub or meta currency today.** The only persistent layer is the pair relationship meter. A base is new design (F).
- **The first real choice is the family**, not the prices: options-only (Slay the Spire style), power plus options (Hades, Ship of Fools), or a visible hub you rebuild (Moonlighter, Cult of the Lamb) (A). Costs come second.
- **Fixed-slot hub, not free placement.** Fallout 4 / Riftbreaker-style free building has no pillar or budget support at 20-25 h/week, and deep sims are praised for depth and criticised for learning curve (B, F).
- **Power creates two bills:** ascension must be rescaled (the model lifts an average player from 25% to 36-39% wins [model]) and replays must carry a frozen profile snapshot (D, F).
- **Premium advantage:** no live-service. Use the calendar or the run loop as pacing limiter, not timers. Skip FOMO, limited-time decor and real-time cooldowns (C).
- **Month 4 and the slice need almost none of it:** the profile schema, a replay header and a T0 "camp" screen showing the pair meter (F).
- **Biggest open fact gap:** no source gave verified hours-to-full-unlock for any title, and Ship of Fools' Lighthouse tiers were not found (A, B).

## 2. The three options

All three keep the run-only Conservatory marks separate from the meta currency (`run_structure.md` §5.4) and share the same hub rule: fixed slots, characters visible, scenes gated by the persistent pair meter.

### Option 1: "Tendrils+" (one currency, small hub, mixed power and options)
- **Currency:** one meta currency, paid on win and loss (loss at about a third of win in the model).
- **Faucets:** run payout, boss and elite drops, first-time milestones. **Sinks:** permanent upgrades (small, capped), service unlocks, decor.
- **Hub (F Layout A "Billet", size M):** one room, about five hotspots, only the playable cast; short barks per host.
- **Upgrade tree:** a short web, plus a difficulty ladder (ascension) to match any power.
- **Pacing [model]:** average player about 56 h to full unlock (casual 97 h, strong 32 h); the 3rd character at about 56 h. Win-gated parts lock out an all-loss player.
- **Risks:** cost growth outrunning income is the most-resented pattern in the sources (Rogue Legacy 2 reviews, A); ascension rescaling; replay snapshot.
- **Scope:** M.

### Option 2: "Hamlet" (a few currencies, building tiers, NPC recruitment)
- **Currencies:** three (a main one plus two scarce ones, modelled as marks, favor, crests).
- **Faucets:** payout, milestones, bosses, bond tiers. **Sinks:** building tiers per room, recruitment, vendor stock tiers; one scarce ceiling item at most (Darkest Dungeon's heirloom totals are the warning: about 2,000 Crests alone to max, B).
- **Hub (F Layout B "Annex", size L):** about seven rooms, four to six NPC portrait sets; defeated figures can unlock rooms only where lore allows. Thalassa cannot be a resident (lore §6.1 and §8); best candidates are Verity (alchemy, her Conservatory affiliation is "proposal, not canon"), Aster (workshop), the Circlet Guard (sparring) and Seraphine (archive).
- **Upgrade tree:** level-gated rows for content on one rail, power on another (Against the Storm's split, B).
- **Pacing [model]:** average about 49 h (casual 85 h, strong 28 h). Faster than Option 1 only because the model gave it a 22% lower main cost and more power points, not more income.
- **Risks:** grind walls from many currencies (Hades II, Darkest Dungeon), more writing and art, loadout power overlaps vertical power.
- **Scope:** L.

### Option 3: "Options-only" (unlock purchases, no power)
- **Currency:** one points currency buying unlocks (characters, cards, relics, scenes, services). No stat power.
- **Hub:** Layout A scenes, gallery and decor; most upgrades are content.
- **Fit:** the cleanest with the deterministic engine and GDD §6 ("change what you fight"), no ascension rescale (D, F). Slay the Spire is the counterpoint; reviewers praise "no permanent power boosts" (A).
- **Pacing [model]:** average about 43 h; casual spread is wide (p10 67 h, p90 146 h) because the model gates unlocks by wins, not by points.
- **Risks:** feels thin without a visible hub; players asked for new unlockable content even in no-power designs (weak evidence, see errata).
- **Scope:** S to M.

**Not an option yet: Layout C "Garrison"** (free-ish base building, XL, post-launch only). Park it.

## 3. Comparison

| | 1 Tendrils+ | 2 Hamlet | 3 Options-only |
|---|---|---|---|
| Currencies | 1 | 3 | 1 |
| Power | small, capped | larger | none |
| Hub | 1 room, 5 hotspots | 7 rooms, 4-6 NPCs | gallery plus decor |
| Ascension rescale | yes | yes | no |
| Replay snapshot | yes | yes | yes (unlock set) |
| Grind risk | medium | highest | low |
| Visible payoff for spending | medium | highest | lowest |
| Art and writing scope | M | L | S-M |
| Best with owner's "vastly expanded Tendrils" anchor | partly | closest | least |
| Casual lock-out risk [model] | medium | medium | highest (win-gated) |

## 4. Ties to the characters, pairs and tiers (F)
- **Relationship meter** (persistent per pair, filled only by fighting together) can unlock hub props, barks and scenes; keep fill fight-only. Pair scenes currently have no designed venue, so the hub could be that venue.
- **Tiers:** hub UI and rooms are T0, portraits and suggestive scenes T1, explicit scenes T2. Each scene is a slot with a T1 fallback and no unlock flag depends on a T2 asset, so it works whether T2 ships in the base game or as DLC (the docs currently disagree on that).
- **Adult-coded rule (adopted from the cross-check):** relationship scenes unlock only for adult-coded characters; every character is 18-60 in the docs.
- **Romance and Spire Codex research** (Gemini 3, Gemini 1) had not landed when this was written. Cross-link `docs/planning/research/romance/` and `spire-codex/` when they do; romance-tied decor and bond-gated upgrades belong to that thread.

## 5. What fits when (F)
| When | Fits |
|---|---|
| Month 4 | Profile schema (relationship integers), replay header (seed plus snapshot hash), paper note on who owns the camp venue |
| Slice (months 5-8) | T0 camp screen with the pair meter and a still gallery; optionally one vendor stall if the slice recommendation (no shop) is reversed |
| Demo (months 9-12) | Same camp, 2-3 characters, a few scenes; first unlocks only if the slice test passes |
| Launch | A slot-based hub (Layout A or B) |
| Post-launch | Layout C, extra squads, DLC rooms |

Open doc gaps to fix before building (14 in F §11): roster size conflicts (36 vs 3-6), no definition of "camp" or the save profile, shop and event nodes already exist in `act_1_map.json`, base game vs DLC tier conflict, no fiction for why defeated bosses return each run.

## 6. Open questions for the owner (5-7; each has a suggested default)

1. **Family:** options-only, power plus options, or power plus a visible hub? *Default: power plus options, small and capped (Option 1), with the difficulty ladder.*
2. **Is loadout (starting HP, relics) allowed to be power?** D counts it as vertical power (+11 to +14 win-rate points); F Layout A includes it. *Default: allow only cosmetic and option-widening loadouts at first.*
3. **How many currencies?** *Default: one meta currency plus the existing run-only marks.*
4. **Hub size:** Billet (M), Annex (L), or park both until after the slice? *Default: Billet after the slice; the T0 camp screen before.*
5. **Win-gating:** should unlocks and ascension require wins? *Default: points-gated content, win-gated ascension only, and a loss payout of at least a third of a win.*
6. **Who lives there:** are Verity, Aster, the Circlet Guard and Seraphine the right first residents, and may defeated enemies unlock as vendors (needs a lore reason)? *Default: playable cast and those four only; no defeated-boss vendors yet.*
7. **Reference games:** is Ship of Fools' Lighthouse the right model? We found no source for its tier tree, so we know it only second-hand.

```ask
[
 {"id": "family", "type": "single", "prompt": "Which family of meta-progression should we build around?",
  "hint": "Suggested default: power plus options, small and capped, with a difficulty ladder",
  "options": ["Options-only (unlocks, no stat power)", "Power plus options, small hub (Tendrils+)", "Power plus options, bigger hub with recruitment (Hamlet)", "Not sure yet, show me prototypes of the camp first"], "other": true, "other_label": "My own idea"},
 {"id": "loadout-power", "type": "single", "prompt": "May starting loadouts (HP, relics) count as permanent power?",
  "hint": "Suggested default: only cosmetic and option-widening loadouts at first",
  "options": ["No, options and cosmetics only", "Yes, small capped power", "Decide after the camp prototype"], "other": true},
 {"id": "currencies", "type": "single", "prompt": "How many persistent currencies?",
  "hint": "Suggested default: one meta currency plus the run-only Conservatory marks",
  "options": ["One", "Two", "Three or more"], "other": true},
 {"id": "hub-size", "type": "single", "prompt": "How big should the first home base be?",
  "hint": "Suggested default: T0 camp screen first, a one-room Billet after the slice",
  "options": ["Camp screen only until the slice passes", "One room, about five hotspots (Billet)", "About seven rooms with NPC recruitment (Annex)", "Free-placement base building (post-launch only)"], "other": true},
 {"id": "gating", "type": "single", "prompt": "What should gate unlocks?",
  "hint": "Suggested default: points for content, wins only for ascension, loss pays at least a third of a win",
  "options": ["Points only", "Points for content, wins for ascension", "Wins for everything"], "other": true},
 {"id": "residents", "type": "multi", "prompt": "Who should live at the base first?",
  "hint": "Suggested default: the four candidates, no defeated-boss vendors yet",
  "options": ["Verity (alchemy)", "Aster (workshop)", "Circlet Guard (sparring)", "Seraphine (archive)", "Defeated enemies as vendors (needs a lore reason)"], "other": true, "other_label": "Other character or idea"},
 {"id": "notes", "type": "text", "prompt": "Anything from Ship of Fools' Lighthouse or other games that you specifically want copied or avoided?", "required": false}
]
```

## 7. Bibliography and evidence
Every claim's links, source types and confidence tags are in the thread files (`thread-a-roguelites.md`, `thread-b-base-builders.md`, `thread-c-gacha-home-systems.md`, `thread-d-economy-math.md`) and `survey-index.md`; cross-check results in `crosscheck-thread-a.md`, `crosscheck-threads-b-c.md`, `crosscheck-threads-d-f.md`, corrected by `errata.md`. Repo claims quote path and section in `thread-f-rogue-play-fit.md`. Wiki, review and dev-talk sources are labelled as such; snippet-only sources are flagged and not used for numbers. Model numbers are assumptions (`model/README.md`).

**Unverified or weak, do not rely on:** Ship of Fools price list and Lighthouse tier tree; Dead Cells banking rule; Hades Mirror totals; any hours-to-unlock figure; the claim that Slay the Spire's developers rejected meta-power (analyst blog only); several Honkai: Star Rail, Wuthering Waves, Granblue, Uma Musume and FGO home mechanics (search snippets only).

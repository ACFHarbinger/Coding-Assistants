# ROSTER-36-001 — a 36-character roster: core cast plus a templated cast

**Status: OWNER-DIRECTED (2026-11-13), updated the same day.** The target size, the two kinds of character, the 8-character core, the squad size, no Early Access and all 36 shipping at launch are the owner's. Everything marked [S] is the team lead's proposal and is not decided. Whether the demo is public is still open; see "Not decided".

## The decision (owner, 2026-11-13)

1. **Aim for 36 characters** (the earlier plan was 4–6 at 1.0, ROSTER-COOP-001 and ROADMAP D6).
2. **Two kinds of character.**
   - **Core cast:** full-arc characters. They must be unique and have strong presence on their own. Charlotte, Scarlett and the Character 3 draft are the first.
   - **Templated cast:** a broader assortment that offers different ways to play already existing abilities and cards. Each has some unique pieces of its own, but the design scope is much less ambitious than a core character's.
3. **Shared cards.** Characters share cards to keep the card count down.
4. **Mix and match.** Once there is a good, solid core pool, some characters get abilities that mix and match existing ones.
5. **Every character, templated ones included, needs a locked concept image** before any other art or card work.
6. **Efficiency by every available trick.** Cost per character is the thing to minimise; no single method is mandated.
7. **8 core characters, in two squads of 4 (owner, 2026-11-13).** A squad is around 4 characters with deep interactions between them. Two squads make 8. That leaves **28 templated characters**.
8. **No Early Access (owner, 2026-11-13: confirmed).** The game goes to a full launch.
9. **All 36 ship at launch (owner, 2026-11-13).** There is no smaller launch roster that grows later.
10. **A public demo is "perhaps"** (owner, 2026-11-13). It is not ruled out and not committed.

## Proposed split and scope per kind [S]

The core size is now the owner's (8, in two squads of 4). The table below is still my proposal for what each kind costs.

| | Core | Templated |
| --- | --- | --- |
| Brief | Full brief on the Charlotte/Scarlett template: arc, foil, voice, relationships | One page: concept, play pattern, voice in a few lines |
| Mechanics | Own core mechanic, as D6 asks (different from earlier characters) | Reuses or recombines existing mechanics; a few cards of its own |
| Cards | 35–45 cards: shared pool plus about 13 or more of its own | Built from the shared pool plus roughly 3–5 own cards |
| Art | Locked concept, every state in the brief, outfits | Locked concept, a smaller state set (neutral, teasing, flustered, defeated) |
| Writing | Barks, arc beats, pair scenes | About 10 barks, no pair arc |
| Pair content | Full pair arcs and combos with other core characters | Bonds by tag or archetype, not authored per pair |

## What this changes

- **Pair relationship meters cannot be authored per pair.** 36 characters give 630 pairs. The relationship meter (GDD §3.1, owner rule of 2026-11-10) stays. With two squads of 4, the deep interactions are the 6 pairs inside each squad (12 bespoke pairs in all). Cross-squad core pairs (16) and everything involving a templated character get lighter, shared bonds by tag or archetype. [S]
- **A squad of about 4 implies a party mechanic that is not designed yet.** Today a run has one player character, and co-op was planned for two players. How a squad of 4 plays in one fight (relay, lanes, swap, a hand per character) is the open design question; hook (e), party relay and lanes, is the existing starting point. [S]
- **A shared card has one set of numbers in `rules_core`** and a shared flag in the card data. Character-specific cards stay character-specific. [S]
- **The rules core must support recombining abilities** from data. That is a requirement on the next rules work, not a number to set now. [S]
- **Cost per character becomes the planning number.** ROSTER-COOP-001 already asks to log hours per character (brief, art, cards, rules code, tests). Log them separately for core and templated characters. [S]
- **The binding constraints are review time, balance testing and writing, not image generation.** The owner's review time per character is a budget to plan for. [S]
- **Identity consistency across states and poses is the art risk.** Identity drift (hair, eye colour, props) multiplies by the roster size. A per-character identity method (a character LoRA or a reference-edge workflow) needs to be settled before the templated cast is mass-produced. [S]

## Supersedes

- The roster ranges in ROADMAP D6 and the Scope row (demo 2–3, first paid release 3–5, 1.0 4–6) as the long-term target. The staged floor stays for now: two characters for the vertical slice, then the demo count the owner fixes.
- The "Roster per stage" table in `ROSTER-COOP-001.md` as the 1.0 target.

## Not decided here

- **Whether the demo is public** or only an internal milestone. The wishlist benchmarks in ROADMAP §8 argue for a public demo (a demo live months before Next Fest earned about 2.5× the median wishlists). Early Access itself is ruled out (EA-001 / #51 can be closed on that basis).
- **Squad composition.** Which 8 characters are core and which 4 form each squad. Charlotte, Scarlett and the Character 3 draft are three; five are not designed. Thalassa's place (stage-1 boss, Charlotte's mentor) is open.
- **How a squad of 4 plays** (see above).
- **Localisation load** for the larger cast (English only for the demo, per the roadmap).

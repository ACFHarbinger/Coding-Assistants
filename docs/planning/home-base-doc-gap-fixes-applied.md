# Home Base Doc-Gap Fixes: Applied (2026-11-24)

Applies the 14 fixes of [`home-base-and-romance-spec-v0.md`](home-base-and-romance-spec-v0.md) §8 on the owner's blanket approval (2026-11-24), using his answers: Annex Scrip (points, win or loss) and Exam Seals (wins, Ascension); True Final Boss is a brand-new endgame boss or duo (Stage 4 / Final Confrontation brief planned, to be written later); Thalassa visiting guest or full resident are both open story options (loyalty to Nyxara and "never coerced" kept); capped power ceiling about +20–25% offset by a steeper Ascension ladder; T2 on Steam = T1 base + separate T2 DLC depot + off-Steam uncensored backup (supersedes the 2026-11-12 base-game wording). No commits made. Not edited: AGENTS.md, banned tags, filter, pipeline tests, tools/ci, vendor, game code or JSON.

| # | File and section | What changed |
| --- | --- | --- |
| 1 | `docs/design/game_design_document.md` §1, §2 | §1 now lists hooks (f) Allure and (c) Stance with HOOK-001 / HOOK-FINAL pointer; §2 pillars renumbered 1–4 (stance, Allure risk, bonds and Annex hub, deterministic sim). |
| 2 | `docs/moon/ROADMAP.md` new §3 | Archival stub "Content tiers and -by-design rules (moved)" pointing to GDD §4 and `steam-adult-dlc-research.md`. |
| 3 | `docs/design/run_structure.md` §3 (after event note) | Note: `act_1_map.json` `event`/`shop` nodes are UI-wiring prototype fixtures (#39); slice recommendation unchanged. JSON not edited. |
| 4 | GDD §4; `run_structure.md` header; `character_2_brief.md` header; `production_roadmap.md` §3 | Owner decision 2026-11-24 recorded: T1 Steam base + T2 Steam DLC depot + off-Steam backup, layered T1/T2 slots; each says it supersedes the 2026-11-12 base-game wording. |
| 5 | `lore_bible.md` §2, §6.1, §8; `run_structure.md` §2, §8 | Sparring-examiner fiction and planned True Final Boss (brief to be written later); Thalassa guest-vs-resident recorded as two open story options, loyalty and consent intact; "not returning" clarified. |
| 6 | GDD §3.3 (new); `run_structure.md` header; `character_2_brief.md` §2.3 | The Annex defined as the "camp"; two currencies; capped power +20–25%; save profile points to `rp-profile@1`. |
| 7 | `run_structure.md` §4; `character_3_brief.md` §10 | Free pre-menu micro-beat slot (3–6 lines, never costs Heal/Smith/Train); full scenes move to the Annex hub; parity note. |
| 8 | `lore_bible.md` §7 pair table; `character_2_brief.md` §2.3 | Added Sabine–Seraphine (Marginalia); Charlotte–Seraphine and Scarlett–Seraphine as `TBD` rows (proposed); Charlotte–Scarlett records Comrades-or-Dating full parity. |
| 9 | `ROSTER-COOP-001.md` banner; `production_roadmap.md` §3 | Banner "superseded on roster count by ROADMAP D9 (36)"; Commercial Release line now 36 (8 core + 28 templated); Slice and Demo unchanged. |
| 10 | `run_structure.md` §9 heading and ToC | Renamed "Vertical Slice (Planned Month 4, Built Months 5–8)" with `production_roadmap.md` §3 pointer; 5 anchor links updated. |
| 11 | `game/docs/rules-v0.md` §9; GDD §2 pillar 4 | `rp-replay-header@1` (seed, rules_version, content_version, snapshot_hash, frozen `rp-profile@1`) documented as the canonical replay contract. |
| 12 | `ROSTER-COOP-001.md` (before "What the code assumes"); `character_2_brief.md` §2.3 | Solo runs default to a player-controlled 2-character party/relay; 1-character solo fills no pair meters (proposed). |
| 13 | `lore_bible.md` §6.4; `elite_2_brief.md` header | Verity's Conservatory affiliation and Annex Apothecary role promoted to canon; Vaelen reagent tie kept as lore hook. |
| 14 | GDD §1 | Hub inspiration recorded (Hamlet, Ship of Fools multi-room hub, Annex & Courtship; Fallout 4 / Riftbreaker free-grid parked post-launch) with links to research dirs and the spec. |

## Not applied or left as is
- `act_1_map.json` untouched, per instruction (fix 3 is a note only).
- The spec's own §8 status column and §9 `ask` board were not edited; this file is the record.
- Older "explicit content in base game" sentences in `character_2_brief.md` and `run_structure.md` are kept as history; the new notes say they are superseded rather than rewriting them.
- Charlotte–Scarlett Comrades-branch text, Charlotte/Scarlett–Seraphine pairs, the Stage 4 brief and the Thalassa choice are explicitly deferred (marked TBD or open).
- All relative links added in the edited docs were checked and resolve; section numbers cited (GDD §2/§3.3/§4, run_structure §2/§4/§5.4/§8/§9, lore §6.1/§6.4/§8, character_3 §10, character_4 §5, spec §2.2/§5.1/§5.2) exist.

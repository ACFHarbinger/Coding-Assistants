# Production Roadmap: Project Rogue Play

*Production schedule, milestone gates, and multi-month delivery timeline for Project Rogue Play, derived from [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md).*

---

## 1. Month One: Prototyping Pair 1 (Hooks f + c)

### Week 1 (12–18 Oct 2026): Rules on Paper, Skeleton in Code
- **Deliverables:** `rules-v0.md` drafted; two 20-card paper prototypes (P-A Allure, P-B Stance); `KEEP-WIPE-001` decision applied; Godot 4.7.2 pin verified; C++20 `rules_core` stub & GDExtension compiling; CTest and GDScript smoke tests green in CI; translation CSV (`strings.csv`) in place.
- **Exit Gate G1:** Both paper prototypes complete 5 solo fights without ambiguity; CI green on Godot 4.7.2.

### Week 2 (19–25 Oct 2026): Rules Core & Simulation Harness
- **Deliverables:** C++20 `rules_core` v0 with data-driven JSON cards and seeded PRNG streams; pure `step(state, action)` API; replay logging; headless `rp_sim` CLI; Godot grey-box combat scene.
- **Exit Gate G2:** `rp_sim` runs **≥ 1,000 complete games/min** on one CPU core; byte-identical replay logs across two machines; digital fight playable end-to-end.

### Week 3 (26 Oct–1 Nov 2026): Both Prototypes Digital & First Experiment
- **Deliverables:** P-A Allure implemented digitally with T1 placeholder presentation; P-B Stance implemented with two-faced card UI; local JSONL telemetry logging; **EXP-001** experiment run and documented.
- **Exit Gate G3:** Both prototypes play a 3-fight run digitally; telemetry parses cleanly; EXP-001 confirms Allure meter decision delta.

### Week 4 (2–8 Nov 2026): Playtests & Month-One Decision
- **Deliverables:** Cross-play between team members; external playtests with 3–5 adults using within-subject counterbalanced protocol; `game/docs/decisions/HOOK-001.md` written.
- **Exit Gate G4 (Month-One Exit):** Median score ≥ 4/5 on "I wanted another run"; ≥ 3 of 5 testers explain hook without help; adult framing comfortable.

---

## 2. Months 2–4: Hook-Testing Pipeline

| Pair | Period | Prototypes Tested | Objective |
| --- | --- | --- | --- |
| Pair 2 | Month 2 | (g) Budgeted route map · (b) Puzzle encounters & counterfactual ledger | Test navigation and tactical optimization hooks |
| Pair 3 | Month 3 | (d) Visible probability manipulation · (a) Forecast | Contrast two distinct information manipulation mechanics |
| Pair 4 | Month 4 | (e) Lanes / party relay · (h) ML / optimization hook | Evaluate multi-character (including a hot-seat co-op test) vs. AI-coach mechanics |

Following Pair 4, the final hook combination is locked in `HOOK-FINAL.md`.

---

## 3. Months 5–12: Vertical Slice, Demo, and Launch

- **Months 5–8:** Build vertical slice (2 characters, ~25 cards each, 1 stage; local 2-player co-op targeted for the demo, kept if the month-4 test passes); open the Steam store page; keep T0/T1/T2 manifest tags; on Steam, T1 ships in the base game and T2 as a separate Steam DLC depot plus an off-Steam uncensored backup (owner, 2026-11-24, supersedes the 2026-11-12 base-game wording; layered T1/T2 scene slots, see [`game_design_document.md`](game_design_document.md) §4); resolve EA-001 (Early Access vs. full launch). Add a small set of short scene clips (image-to-video from locked key art) for presented moments in that stage — story or romance beats, and a boss or stage introduction — not long-form video. See the [Short AI Animations Guide](guides/image_gen/short_ai_animations_guide.md) and the [AI Game Development Guide](guides/ai_game_development_guide.md).
- **Months 9–12:** English-only public Steam Demo with 2–3 characters, one full stage with its boss (three bosses developed for later experiments), and local co-op if achievable; participate in Steam Next Fest; validate wishlist gates (target ≥ 8,000 for launch go/no-go). Carry a handful of short scene clips in the demo stage, grown from the vertical-slice set.
- **Commercial Release:** Full launch on Steam with **36 characters** (8 core + 28 templated; `ROADMAP.md` D9, which supersedes the earlier 3–5 at first paid release and 4–6 at 1.0 ranges of `ROSTER-COOP-001`; fix 9, proposed, applied on the owner's blanket approval 2026-11-24); online co-op is a stretch goal decided after the demo; Simplified Chinese, Korean, and Japanese localizations delivered via machine translation with human review.

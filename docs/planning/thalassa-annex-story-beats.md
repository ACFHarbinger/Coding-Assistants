# Thalassa in the Annex — Visiting Guest vs. Full Resident Story Beats

**Status: proposal for owner review, guidelines not rules. Nothing here is canon or locked.**

- **Author:** Gemini-C (Fernandes's), 2026-11-24 · **Issue:** `#173`
- **Owner Direction (2026-11-24, `c13a4e1b…`):** The owner will **try both** — Thalassa as a **Visiting Annex Guest** (Path A) and as a **Full Annex Resident** (Path B) — to compare how each plays and feels.
- **Non-Negotiable Canon Guardrails (`lore_bible.md` §6.1, §8; `boss_1_brief.md` §9.1, §9.4, §9.8):**
  1. **Adult-coded only:** Thalassa (**32**), Nyxara (**30**), Charlotte (**28**), Sabine (**24**), Seraphine (**25**). All scene beats stay at `T0`/`T1`/`T2` tier labels with zero explicit prose.
  2. **Loyalty to Nyxara is kept & willing:** Thalassa chose to stay with Nyxara after learning Rose acted alone; her "Master NYX" brand only prevents attacking Nyxara and gives no other control. **Never coerced, never captured as a trophy, never "rescued" out of her devotion.**
  3. **Existing Stage 1 gates stay intact:** Every run still gets her free warning (*"I only ever saw one of them"*), the post-exam field note still unlocks before Stage 3, and **Charlotte + Scarlett defeating Thalassa together** remains their Threshold 4 side-quest gate (unlocking *Duet* with full Comrades/Dating parity).

---

## 1. Quick Comparison: Path A vs. Path B

| Dimension | Path A — **Visiting Annex Guest** *("The Truce Examiner")* | Path B — **Full Annex Resident** *("The Quartered Arbiter")* |
| --- | --- | --- |
| **Core Premise** | Still lives at the Sanctum with Nyxara; drops into the Annex Sparring Hall & Parlour on explicit truce passes to drill Charlotte's squad for Stage 4. | Nyxara formally seconds Thalassa to the Annex as permanent liaison & drillmaster (opening the **Arbiter's Alcove**) while both keep their bond openly; Nyxara can visit. |
| **Unlock Trigger** | Defeat Thalassa (Stage 1) + defeat Twin Sovereigns (Stage 3) + survive/lose the initial **True Final Boss** encounter (activating the Annex Sparring Truce). | All of Path A **plus** completing a Truce Assessment (e.g., clearing Stage 1–3 with Ascension/Exam modifiers active) + spending `Annex Scrip` (`points`) on the Arbiter's Alcove. |
| **Loyalty to Nyxara** | **100% intact:** she explicitly returns to Nyxara after every visit and speaks warmly/proudly of her without apology. | **100% intact:** dual-loyalty truce pact — she keeps her brand & Nyxara's token openly, never defects, and late beats include Nyxara visiting her quarters (`poses_guide` §11/§21). |
| **Stage 1 Boss Role Change** | Bitter grievance barks shift into **stern, proud sparring-examiner barks** (*"Still telegraphing your left stance, Charlotte."*). | Official **Scheduled Live-Fire Assessment** (*"Conservatory floor, midnight — show me you're ready for Stage 4."*), escalating directly with **Ascension (`Exam Seals`)**. |
| **Hub Services & Unlocks** | Periodic visitor barks, sparring feedback, 1 short Truce Check-In per visit, 1 optional `T1`/`T2` truce CG slot. No dedicated room or shop. | Permanent **Drillmaster / Exam Trainer** (Brace & Allure counterplay drills), **Preferred Decor Set**, `1/run` hangout/gift loop, full Comrades/Dating & Nyxara-aware polycule hooks. |
| **Art Cost Estimate** | **Low (S):** `1` casual-jacket truce portrait set (4 expressions) + `1` optional layered `T1`/`T2` CG slot (`0` new room backdrops). | **Medium–High (M–L):** `1` full resident portrait/idle set (6 expressions + hub idle) + `1` Arbiter's Alcove `T0` room/prop set + `2–3` layered `T1`/`T2` CG slots. |
| **Writing Cost Estimate** | **Low (S):** 5 short hub beats (~1,200 words) + ~15 post-truce Stage 1 sparring barks. | **Medium (M):** 6 arc beats + 4-threshold/polycule scenes + preferred-decor vignette + ~35 hub/combat/Ascension barks (~3,500–4,500 words). |
| **Best Fit** | Fastest to prototype & playtest in **Demo / Early 1.0**; zero friction with `lore_bible.md` §8 ("not returning"). | Richer **Hamlet + Annex & Courtship** payoff for **Full 1.0**; turns Thalassa into an active mentor/trainer and unlocks Nyxara-aware group scenes. |

> **Natural Synthesis Option (Staged A → B):** Path A and Path B do **not** have to be mutually exclusive! Path A can serve as the **Act 1 / First-Clear state** (visiting guest right after the Stage 4 truce), and completing her **Truce Assessment + upgrading the Sparring Hall to L3** can optionally promote her into **Path B** (Arbiter's Alcove resident) if the owner likes both!

---

## 2. Path A — Visiting Annex Guest (*"The Truce Examiner"*)

### Trigger & Profile Keys
- **Requires:** `meta_unlocks` contains `boss_cleared:thalassa`, `boss_cleared:twin_sovereigns`, and `event:stage4_first_defeat` (the Annex Sparring Truce).
- **Hub Presence:** Appears in the **Sparring Hall** or **Parlour** after ~1 in 2 runs (deterministic hub counter, clear `!` marker when a new beat is ready). Never claims a bunk.

### Five Story Beats (Short Outline)

1. **Beat 1 — *The Unannounced Inspection* (Sparring Hall, `T0`/`T1`):**
   - Thalassa walks into the Annex Sparring Hall uninvited, jacket slung over one shoulder, hands raised in an easy, cocky truce (*"Relax, Lieutenant. If I were here on Nyxara's business, I wouldn't have knocked."*).
   - She names the True Final Boss threat bluntly: she saw what Stage 4 did to the squad, and she refuses to let the one officer she trained get erased by someone outside the Conservatory.
   - **Loyalty cue:** When Charlotte asks if she's coming back to the squad, Thalassa grins and taps her collarbone scales and hip — *"Don't get sentimental. I have a home and someone waiting for me. I'm here to fix your guard, not move back into the barracks."*
2. **Beat 2 — *The Margin Note* (Parlour / Archive, `T1`):**
   - Triggered if Sabine and/or Seraphine have completed *Field notes* / *Marginalia*. Thalassa sees Charlotte's field book — the list of the wounded Sabine kept, with Thalassa's own name squeezed into the margin in Seraphine's handwriting.
   - She finally hears the unvarnished truth of the retreat from Sabine (no betrayal, just a squad that thought she was dead). Thalassa exhales, drops the old bitterness without rewriting her new life: *"Good to know I wasn't tossed away. Doesn't change who pulled me back together, though."*
3. **Beat 3 — *The Unfinished Contract* (Fixer's Alcove, `T1`):**
   - Short, sharp banter with Scarlett. Scarlett notes dryly that the contract on Thalassa was never paid out and that the seat she kept warm is hers permanently now.
   - Thalassa approves — teasing Scarlett about keeping Charlotte upright (*"You're mean, sneaky, and completely obsessed with her. Honestly? Better than half the officers I served with."*). Scarlett's client stays strictly unnamed.
4. **Beat 4 — *Gloves Off* (Sparring Hall → Stage 1 Ascension Hook, `T0`/`T1`):**
   - Thalassa reviews Charlotte's last Stage 1 exam and announces that from here on, every Stage 1 fight at higher **Ascension (`Exam Seals`)** is a real drill for Stage 4 — faster Charge windows, smarter Brace timing, zero mercy on sloppy hands.
   - Unlocks her **post-truce Stage 1 sparring bark set** (replacing aggrieved dialogue with sharp, proud mentorship).
5. **Beat 5 — *One Drink Before Midnight* (Parlour, Optional Consensual `T1` / Layered `T2` Slot):**
   - After clearing a high-Ascension Stage 1 exam, Thalassa stays for one late drink before heading back to the Sanctum.
   - **Platonic Comrades branch:** Two equals clinking glasses — Charlotte stops flinching around her mentor's new form; Thalassa tips Charlotte's cap with a fond grin and heads back to Nyxara.
   - **Optional Romantic / Consensual-Flirt branch (`T1` mandatory + optional `T2` overlay):** Framed explicitly with Nyxara's open knowledge and blessing (never cheating, never undermining *Thalassa's Reward*), keeping the tone confident, teasing, and mutual — then she leaves at dawn back to the Sanctum.

### What Changes in Path A
- **Scenes:** 5 lean, high-impact visitor beats; zero hub chore loop.
- **Sparring Role:** Stage 1 boss dialogue updates dynamically; Ascension tiers gain tailored mentor-examiner barks.
- **Cost:** **S** (`1` portrait set, `0` room assets, `1` optional layered CG).

---

## 3. Path B — Full Annex Resident (*"The Quartered Arbiter"*)

### Trigger & Profile Keys
- **Requires:** All Path A triggers **plus** clearing a dedicated **Truce Assessment** (`quest:thalassa_truce_assessment` — e.g., beating Stage 1 at Ascension 1+ or beating the Nyxara+Thalassa Duo Exam) **plus** unlocking `room:sparring_hall:l2` and spending `Annex Scrip` (`points`) to open `room:arbiter_alcove:l1` (`resident:thalassa`).
- **Hub Presence:** Permanent resident in the **Arbiter's Alcove** (annexed off the Sparring Hall) with daily/per-run presence, trainer menu, preferred decor slot, and `1/run` hangout/gift hook.

### Six Story Beats (Short Outline)

1. **Beat 1 — *The Liaison Pact* (Command Table, `T1`):**
   - Following the Truce Assessment, Thalassa arrives with an official Sanctum-Conservatory truce seal from **Nyxara**: the True Final Boss threatens both halls, so Nyxara has seconded her favourite to the Annex as full-time **Combat Liaison & Drillmaster**.
   - **Loyalty cue:** Thalassa lays out the terms clearly — *"I'm taking the corner room off the ring. I train your squad, I keep my brand, and when Nyxara sends word, my evenings are hers. Clear?"* Pure adult negotiation; zero coercion.
2. **Beat 2 — *Moving In — The Arbiter's Alcove* (Arbiter's Alcove, `T0`/`T1` Preferred Decor Vignette):**
   - Unlocks Thalassa's **Preferred Decor Set** (*Dull-steel weapon rack, green-flame oil brazier, salted-tea kettle, and a crimson-ribboned Sanctum dispatch case from Nyxara*).
   - Placing the set triggers a warm vignette where Charlotte brings a fresh field jacket and Thalassa laughs, hanging her dogtags beside Nyxara's ribbon — visually proving both halves of her life coexist cleanly.
3. **Beat 3 — *Old Squad, New Terms* (Parlour / Infirmary, `T1`):**
   - Full reconciliation with **Charlotte, Sabine, and Seraphine** (incorporating *Field notes* & *Marginalia*). Thalassa acknowledges Sabine stayed with the wounded, respects Seraphine's honesty about the Nyx tattoos, and formally hands Charlotte the tactical lead: *"You don't need a mentor anymore, Commander. You need a sparring partner who hits back."*
4. **Beat 4 — *Two Equals & an Assassin* (Fixer's Alcove / Sparring Hall, `T1`):**
   - Scarlett and Thalassa spar in the ring over the old contract — turning friction into fierce, teasing mutual respect. Unlocks a **cross-pair banter set** when Scarlett and Thalassa share hub scenes (Scarlett's client remains unnamed).
5. **Beat 5 — *Full-Time Drillmaster & Duo Trials* (Sparring Hall, `T0`/`T1` Gameplay Hook):**
   - Thalassa opens bespoke **Arbiter Drills** inside the Sparring Hall: practice fights teaching Brace timing, Allure threshold holding, and multi-target focus (mirroring Stage 3 & Stage 4 pressure), plus **Ascension briefing barks** that explain new enemy patterns before you embark.
   - Her Stage 1 boss encounter is now framed as a **Scheduled Live-Fire Exam** (*"No holding back on the exam floor — make me proud, and make me work for it."*).
6. **Beat 6 — *Shared Allegiance / Consensual Group & Pair Peak* (Arbiter's Alcove / Bathhouse, `T1` + Optional `T2` Overlay):**
   - **Platonic Comrades branch (100% parity):** Grants the exact same mechanical rewards (Arbiter's Drillmaster perk + capped comfort/keepsake + Duo Trial unlock); culminates in an intimate, grounded mentor-to-equal salute and shared drink before Stage 4.
   - **Optional Romantic / Polycule branch (`poses_guide` §11, §21):** Because Thalassa's devotion to Nyxara is never erased, any romantic path with Charlotte (or Charlotte+Scarlett) is explicitly **open and consensual with Nyxara's knowledge** — and in late-game/post-Stage-3 scenes, **Nyxara herself can visit the Arbiter's Alcove** for a rare, negotiated adult truce night (connecting directly to the existing Nyxara–Thalassa–Vaelen visual vocabulary in `poses_and_romance_scenes_guide.md` §21 without breaking canon!).

### What Changes in Path B
- **Scenes:** Deep multi-stage hub presence, Preferred Decor vignette, full reconciliation ensemble beats, and optional Nyxara-aware polycule culmination.
- **Sparring Role:** Permanent Annex Drillmaster & Ascension briefer + Stage 1 Scheduled Live-Fire Exam.
- **Cost:** **M–L** (full resident portrait/idle set, `T0` Alcove backdrop & props, `2–3` layered `T1`/`T2` CGs, full dialogue/bark suite).

---

## 4. Owner Decision (`ask` Board)

```ask
[
 {
  "id": "thalassa-annex-path",
  "type": "single",
  "prompt": "After comparing Path A (Visiting Guest) and Path B (Full Resident), how should we plan Thalassa's Annex arc?",
  "hint": "Suggested default: Staged A -> B — ship Path A (Visiting Guest) first in Demo/early 1.0, then promote her to Path B (Arbiter's Alcove Resident) after completing her Truce Assessment.",
  "options": [
   "Staged A -> B: Visiting Guest after first Stage 4 defeat, promoted to Full Resident after Truce Assessment",
   "Path A only: Visiting Annex Guest (leaner art/writing, keeps her living at the Sanctum)",
   "Path B only: Full Annex Resident immediately after the truce trigger (max hub presence & Nyxara visits)"
  ],
  "other": true
 },
 {
  "id": "thalassa-nyxara-visits",
  "type": "yesno",
  "prompt": "If Thalassa becomes an Annex resident (Path B or Staged A->B), should Nyxara be allowed to make occasional truce visits to Thalassa's quarters in late-game scenes?",
  "hint": "Keeps Thalassa's willing devotion to Nyxara front-and-center and connects directly to poses_and_romance_scenes_guide.md §11/§21."
 }
]
```

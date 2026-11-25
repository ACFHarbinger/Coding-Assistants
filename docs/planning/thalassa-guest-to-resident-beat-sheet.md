# Thalassa Annex Arc — Staged Guest-to-Resident Beat Sheet (`#187`)

**Status: proposal for owner review, guidelines not rules. Zero game code, save-key wiring, or assets added. Does NOT design the Stage 4 final boss.**

- **Author:** Gemini-C (Fernandes's), 2026-11-24 · **Issue:** `#187`
- **Owner Decisions Locked In (2026-11-24):**
  1. **Staged Guest → Resident Path:** Thalassa enters the Annex as a **Visiting Guest** after the squad's first **Stage 4 defeat**, is promoted to **Full Annex Resident** (*Arbiter's Alcove*) after completing a **Truce Assessment**, and **Nyxara may make occasional truce visits** in late-game scenes.
  2. **Final Boss Scope Boundary:** The Stage 4 final boss is the owner's own design (with Codex and Grok Bot). This beat sheet treats Stage 4 strictly as *"the Stage 4 confrontation / first Stage 4 defeat"* and invents zero boss names, lore, factions, appearances, or fight mechanics.
  3. **Supersedes A-vs-B comparison:** Builds directly on [`thalassa-annex-story-beats.md`](thalassa-annex-story-beats.md) (`#173`), [`home-base-and-romance-spec-v0.md`](home-base-and-romance-spec-v0.md) (`#167`), [`lore_bible.md`](../design/bibles/lore_bible.md) (§6.1, §8), [`boss_1_brief.md`](../design/characters/boss_1_brief.md) (§9.1–§9.8), and [`rest-node-pair-micro-beats.md`](rest-node-pair-micro-beats.md) (`#178`).
- **Non-Negotiable Canon & Consent Guardrails:**
  - **Strictly adult-coded (18–60):** Thalassa (**32**), Nyxara (**30**), Charlotte (**28**), Scarlett (adult), Sabine (**24**), Seraphine (**25**).
  - **Loyalty to Nyxara kept openly and willingly:** Thalassa chose to stay with Nyxara after learning Rose acted alone; her *Master NYX* brand only prevents attacking Nyxara and gives no other control (`lore_bible.md` §6.1, §8). She is **never coerced, never captured as a trophy, and never "rescued" out of her devotion**.
  - **Existing Stage 1 gates preserved:** Every run keeps her free warning (*"I only ever saw one of them"*), the post-exam field note still tells the capture before Stage 3, and **Charlotte + Scarlett defeating Thalassa together** remains their Threshold 4 side-quest gate (`character_2_brief.md` §2.3).
  - **Intentional mysteries untouched:** Scarlett's client remains unnamed; Charlotte's childhood friend remains unnamed; Thalassa's combat silhouette keeps her cropped field jacket, combat boots (never high heels), dogtags, violet scales tattoo, violet tentacles, and green-flame pistol.
  - **Tier & Parity Contract:** All beat prose below stays strictly `T0` / `T1` (zero explicit prose). Optional late `T2` slots carry a mandatory **1:1 `T1` fallback**. Every bond-branching beat ships full **Platonic Parity (Comrades)** alongside optional **Romance / Open-Polycule** variants.

---

## 1. Staged Arc State Machine & Proposed Triggers (`rp-profile@1`)

All `meta_unlocks` keys and numeric thresholds below are **`[H]` proposals**, non-wired until approved and added to `game/data/hub/annex_wings.json`.

```mermaid
flowchart LR
  S0["Stage 0: Chief Examiner<br/>(Stage 1 Boss Only)"]
  S1["Stage 1: Visiting Guest<br/>(guest:thalassa)"]
  TA["Gate: Truce Assessment<br/>(quest:thalassa_truce_assessment)"]
  S2["Stage 2: Annex Resident<br/>(resident:thalassa · room:arbiter_alcove:l1)"]
  NV["Late Hook: Nyxara Truce Visits<br/>(event:nyxara_truce_visit)"]

  S0 -->|"boss_cleared:thalassa +<br/>boss_cleared:twin_sovereigns +<br/>event:stage4_first_defeat"| S1
  S1 -->|"Guest beats G1-G4 +<br/>room:sparring:l2"| TA
  TA -->|"Clear Truce Assessment +<br/>Annex Scrip (points) [H]"| S2
  S2 -->|"boss_cleared:twin_sovereigns +<br/>Resident beats R1-R3"| NV
```

| Stage | Profile State (`rp-profile@1` Proposal) | Hub Presence | In-Run Stage 1 Role |
| --- | --- | --- | --- |
| **0. Pre-Truce** | Default (before first Stage 4 defeat) | Absent from Annex | Canon Stage 1 exam boss; aggrieved toward squad; free warning + post-exam field note + Charlotte–Scarlett T4 gate. |
| **1. Visiting Guest** | `boss_cleared:thalassa` + `boss_cleared:twin_sovereigns` + `event:stage4_first_defeat` → sets `guest:thalassa` | Visits **Sparring Hall** or **Parlour** every ~1–2 runs (`!` badge when a beat is ready); never claims a bunk; returns to Sanctum after each visit. | Post-truce **stern, proud sparring examiner**; grievance lines replaced by sharp tactical coaching. |
| **2. Truce Assessment** | `guest:thalassa` + `room:sparring:l2` + Guest Beat G4 seen → unlocks `quest:thalassa_truce_assessment` | Issues formal assessment challenge in Sparring Hall; Nyxara co-signs the liaison terms upon clear. | **Live-Fire Truce Assessment** (Stage 1 exam at Ascension 1+ `[H]`, or Nyxara+Thalassa Duo Exam when unlocked). |
| **3. Full Resident** | `quest:thalassa_truce_assessment` + Annex Scrip (`points` `[H]`) → sets `resident:thalassa` & `room:arbiter_alcove:l1` | Permanent resident in the **Arbiter's Alcove** off the Sparring Hall; Drillmaster menu, Preferred Decor set, `1/run` hangout/gift hook, and occasional **Nyxara Truce Visits** (`event:nyxara_truce_visit`). | **Scheduled Live-Fire Assessment** scaling cleanly with **Ascension (`Exam Seals`)**; pre-run Ascension briefing barks. |

---

## 2. Phase 1 — Visiting Guest Beats (`G1`–`G4`)

Thalassa still lives at the Sovereign Sanctum with Nyxara and drops into the Annex strictly on truce passes after the squad's first Stage 4 defeat.

### Beat G1 — *The Unannounced Inspection*

- **Phase:** Visiting Guest · **Venue:** Sparring Hall · **Tier:** `T0`
- **Trigger (proposal):** First Annex return after `event:stage4_first_defeat` (with `boss_cleared:thalassa` and `boss_cleared:twin_sovereigns`). Grants `guest:thalassa`.
- **Cast:** Thalassa (32), Charlotte (28).
- **Dramatic Turn:** Thalassa walks into the Sparring Hall jacket slung over one shoulder, hands raised in a cocky truce. She names why she is here — she saw what the Stage 4 confrontation did to Charlotte's squad, and she refuses to watch the officer she trained get erased — while making her loyalty to Nyxara unmistakable from sentence one.
- **Draft Anchor Lines (`T0`):**
  > **Thalassa** *(confident, hands up)*: "Relax, Lieutenant. If I were here on Nyxara's business, I wouldn't have knocked."
  > **Charlotte** *(neutral, hand on cap brim)*: "You are standing in our sparring ring, Grand Arbiter. State your terms."
  > **Thalassa** *(teasing, tapping her dogtags)*: "Simple. I saw how Stage 4 chewed through your guard. I am not letting my best student walk back through that door with sloppy footwork."
  > **Charlotte** *(neutral, quiet)*: "Does that mean you are coming back to the squad?"
  > **Thalassa** *(confident, easy grin)*: "Don't get sentimental, Charlotte. I have a home and someone waiting for me at the Sanctum. I'm here on a truce pass to fix your stance—nothing else."

### Beat G2 — *The Margin Note*

- **Phase:** Visiting Guest · **Venue:** Parlour / Archive · **Tier:** `T1`
- **Trigger (proposal):** `guest:thalassa` + G1 seen (+ enhanced lines if `quest:field_notes` and/or `quest:marginalia` are complete).
- **Cast:** Thalassa (32), Charlotte (28), Sabine (24), Seraphine (25).
- **Dramatic Turn:** Thalassa sees Charlotte's field book open on the table — Sabine's seven-name list of the wounded from the retreat, with Thalassa's name squeezed into the margin in Seraphine's ink (`rest-node-pair-micro-beats.md` §2–§3). She hears the unvarnished truth: nobody tossed her aside; they genuinely believed she was dead. Thalassa exhales and lets go of the old squad grievance without rewriting her willing devotion to Nyxara.
- **Draft Anchor Lines (`T1`):**
  > **Sabine** *(neutral, clinical)*: "Seven names. Every one of them walked out because I stayed with the stretchers. We thought you were gone, Thalassa."
  > **Seraphine** *(neutral, composed)*: "I added the eighth name in the margin after the Conservatory exam. The record is complete."
  > **Thalassa** *(neutral, thumb brushing the margin ink, quieter than usual)*: "So it wasn't a knife in the back. Just a bad night and a short headcount."
  > **Charlotte** *(flustered, guarded)*: "I still should have gone back for you."
  > **Thalassa** *(confident, snapping the book gently shut)*: "Good to know I wasn't thrown away. Doesn't change who pulled me back together, though—so stop wearing that face like a funeral coat."

### Beat G3 — *The Unfinished Contract*

- **Phase:** Visiting Guest · **Venue:** Fixer's Alcove · **Tier:** `T1`
- **Trigger (proposal):** `guest:thalassa` + G1 seen + Scarlett present.
- **Cast:** Thalassa (32), Scarlett (adult).
- **Dramatic Turn:** First hub confrontation between the contract target and the assassin who took her seat. Scarlett's client remains strictly unnamed. Thalassa teases Scarlett for keeping Charlotte upright and accepts that the seat belongs to Scarlett permanently.
- **Draft Anchor Lines (`T1`):**
  > **Scarlett** *(teasing, adjusting her single opera glove)*: "Well, well. My unpaid contract, wandering into my alcove without an appointment."
  > **Thalassa** *(confident, cocky grin)*: "Whoever hired you clearly didn't brief you on my tentacles—or on how stubborn Charlotte gets when cornered."
  > **Scarlett** *(confident, sharp)*: "My client's business is closed, and your old chair is mine now. Do not touch my racks."
  > **Thalassa** *(teasing, stepping back with hands raised)*: "Relax, assassin. You're sharp, territorial, and you actually watch her flank. Honestly? Better company than half the officers I served with."

### Beat G4 — *One Drink Before Midnight*

- **Phase:** Visiting Guest (Phase 1 Capstone) · **Venue:** Parlour · **Tier:** `T1` *(optional layered `T2` slot backed by mandatory `T1`)*
- **Trigger (proposal):** `guest:thalassa` + G2 seen + any post-truce Stage 1 clear.
- **Cast:** Thalassa (32), Charlotte (28).
- **Dramatic Turn:** Thalassa stays for one late drink before heading back to the Sanctum. Closes the guest phase and opens the door to the **Truce Assessment**.
- **Comrades Variant (Platonic Parity — `T1`, 4 lines):**
  > **Thalassa** *(confident, clinking glasses)*: "You didn't flinch once when phase two opened tonight. Took you long enough, Commander."
  > **Charlotte** *(confident, tipping her cap slightly)*: "You stopped fighting like you wanted to punish me. That helped."
  > **Thalassa** *(neutral, standing and slinging her jacket on)*: "Pass a real Truce Assessment next time and maybe I'll ask Nyxara to second me here full time. Until then—keep your guard high."
  > **Charlotte** *(neutral, steady)*: "Safe walk back to the Sanctum, Thalassa."
- **Optional Romance / Open-Flirt Variant (`T1` mandatory + optional `T2` overlay, 5 lines — explicitly non-exclusive, with Nyxara's open knowledge):**
  > **Thalassa** *(teasing, leaning one elbow on the Parlour table)*: "Look at you—holding my gaze without hiding behind that cap. Nyxara warned me you'd grow teeth eventually."
  > **Charlotte** *(flustered, steady)*: "You told Nyxara you were drinking here tonight?"
  > **Thalassa** *(confident, warm grin)*: "Of course I did. No secrets on my brand, Charlotte—and she enjoys hearing who manages to keep up with me."
  > **Charlotte** *(flustered, meeting her hand across the glass)*: "Then earn your own corner of the Annex, and stop making me wait between truce passes."
  > **Thalassa** *(teasing, rising toward the door)*: "Pass my Truce Assessment first, Lieutenant. Dawn belongs to the Sanctum—for now."

---

## 3. Promotion Gate — Beat TA: *The Truce Assessment*

- **Phase:** Guest → Resident Promotion Gate · **Venue:** Sparring Hall → Stage 1 Live-Fire Exam → Command Table · **Tier:** `T0` / `T1`
- **Trigger (proposal `[H]`):**
  1. Guest beats `G1`–`G4` seen (`guest:thalassa`).
  2. `room:sparring:l2` unlocked in the Annex (so the Sparring Hall can host formal drills).
  3. **In-Run Assessment Objective `[H]`:** Defeat Thalassa in Stage 1 with **Ascension ≥ 1** active (`Exam Seals` ladder) — OR, once Duo Bosses are active at higher Ascension, clear the **Nyxara + Thalassa Duo Exam** (either completes `quest:thalassa_truce_assessment`).
  4. **Hub Room Purchase `[H]`:** Spend **Annex Scrip** (`points`, `[H]` `380` Scrip) at the Sparring Hall board to outfit **`room:arbiter_alcove:l1`** → sets **`resident:thalassa`**.
- **What the Assessment Tests (Rules-Core Fit):**
  - Strictly uses Thalassa's documented Stage 1 exam kit (`boss_1_brief.md` §9.3) under Ascension scaling: Phase 1 green-flame pistol Charge literacy, Phase 2 two-hit tentacle burst, and discipline around her single announced **Brace** (no invented rules primitives).
- **Post-Assessment Liaison Pact Scene (Command Table, `T1`, 5 lines):**
  > **Thalassa** *(confident, setting a crimson-sealed Sanctum dispatch on the Command Table)*: "Clean clear. Better block discipline than I expected, and you didn't waste Climax into my Brace."
  > **Charlotte** *(neutral, inspecting the wax seal)*: "Nyxara signed a formal secondment?"
  > **Thalassa** *(confident, crossing her arms)*: "Stage 4 is everybody's problem, Commander—the Conservatory's and the Sanctum's alike. Nyxara agreed to lend me out on three conditions."
  > **Thalassa** *(teasing, ticking fingers)*: "One: I take the corner alcove off the Sparring Hall. Two: I keep my brand and my loyalty open. Three: when Nyxara sends word, my evenings—or a truce chair in my alcove—are hers. Clear?"
  > **Charlotte** *(confident, signing the Annex billet ledger)*: "Clear. Welcome to the Annex, Grand Arbiter."

---

## 4. Phase 2 — Full Resident Beats (`R1`–`R5`, incl. Nyxara Truce Visits)

Thalassa now resides permanently in the **Arbiter's Alcove** (`room:arbiter_alcove:l1`, annexed off the Sparring Hall) as Combat Liaison & Drillmaster.

### Beat R1 — *Moving Into the Arbiter's Alcove* (Preferred Decor Vignette)

- **Phase:** Resident · **Venue:** Arbiter's Alcove · **Tier:** `T0` / `T1`
- **Trigger (proposal):** `resident:thalassa` + `room:arbiter_alcove:l1` + owning/placing `decor:thalassa_plaque` (*Arbiter's Dogtag & Scales Plaque*, dull-steel rack, salted-tea kettle, crimson-ribboned Sanctum dispatch case).
- **Cast:** Thalassa (32), Charlotte (28).
- **Dramatic Turn:** Charlotte brings a fresh field jacket for the alcove rack; Thalassa hangs her dull-steel dogtags right beside Nyxara's crimson ribbon — visually affirming that her military past and her chosen devotion to Nyxara coexist cleanly without contradiction.
- **Draft Anchor Lines (`T0`):**
  > **Charlotte** *(neutral, setting a folded charcoal field jacket on the rack)*: "Standard Annex quartermaster issue. No gold piping—I remembered your rule."
  > **Thalassa** *(confident, looping her dogtags on the hook next to a crimson ribbon)*: "Good memory, Commander. Dull steel on the left, Sanctum ribbon on the right. Both fit on one wall."
  > **Charlotte** *(neutral, faint smile)*: "Tea kettle's salted. Sabine left clean bandages on the lower shelf."
  > **Thalassa** *(teasing, pouring two cups)*: "Careful. Treat me this well and I'll actually have to earn my rent in the sparring ring."

### Beat R2 — *Old Squad, New Terms*

- **Phase:** Resident · **Venue:** Parlour · **Tier:** `T1`
- **Trigger (proposal):** `resident:thalassa` + `room:infirmary:l1` + `room:archive:l1`.
- **Cast:** Thalassa (32), Charlotte (28), Sabine (24), Seraphine (25).
- **Dramatic Turn:** Full ensemble closing of the old mentorship hierarchy. Thalassa thanks Sabine for keeping the seven alive, acknowledges Seraphine's scholarly spine, and formally hands Charlotte the lead as an equal commander rather than a student.
- **Draft Anchor Lines (`T1`):**
  > **Thalassa** *(confident, leaning back in the Parlour chair)*: "Sabine kept the wounded breathing. Seraphine kept the academy honest. And Charlotte kept this whole outfit from tearing itself apart."
  > **Sabine** *(neutral, small closed smile)*: "You still take unnecessary hits when you show off, Thalassa. I can see the seams."
  > **Seraphine** *(teasing, tapping her quill)*: "For the record, Grand Arbiter, my Ledger notes your telegraph is two tenths slower when you gloat."
  > **Thalassa** *(confident, nodding to Charlotte)*: "Point taken. You don't need a mentor anymore, Commander—you need a sparring partner who hits back."

### Beat R3 — *Two Equals & an Assassin*

- **Phase:** Resident · **Venue:** Sparring Hall · **Tier:** `T1`
- **Trigger (proposal):** `resident:thalassa` + `pair:charlotte+scarlett >= T4` (works identically for Comrades or Dating!).
- **Cast:** Thalassa (32), Scarlett (adult).
- **Dramatic Turn:** Thalassa and Scarlett settle the lingering edge of the old contract inside the sparring ring. Turns contract tension into sharp, teasing mutual respect without ever naming Scarlett's client.
- **Draft Anchor Lines (`T1`):**
  > **Scarlett** *(confident, cane-blade lowered to salute)*: "Three bouts, no poison, and you didn't once cross my glove line without asking. Civilized, for a kraken."
  > **Thalassa** *(teasing, wiping sweat from her brow)*: "Fastest footwork I've seen since the Sanctum. Shame whoever hired you never saw you work for free."
  > **Scarlett** *(teasing, sharp smile)*: "I never work for free, Grand Arbiter. I simply choose who I collect from."
  > **Thalassa** *(confident, tossing Scarlett a clean towel)*: "Keep watching her back like that and we won't have a problem, assassin."

### Beat R4 — *Nyxara's Truce Visit* (Owner-Confirmed Occasional Truce Visit)

- **Phase:** Resident (Late-Game Hook) · **Venue:** Arbiter's Alcove / Parlour · **Tier:** `T1` *(plus optional layered `T2` DLC slot backed by mandatory `T1`)*
- **Trigger (proposal):** `resident:thalassa` + `boss_cleared:twin_sovereigns` + R1 seen → enables `event:nyxara_truce_visit` (periodic late-game visitor event, clear `!` indicator; strictly opt-in).
- **Cast:** Nyxara (30), Thalassa (32), Charlotte (28) *(+ Scarlett optional cameo)*.
- **Dramatic Turn:** Nyxara arrives at the Arbiter's Alcove under the formal truce seal to check on her favourite, bringing crimson-sealed Sanctum wine and razor-sharp teasing. Honors *Thalassa's Reward* (`lore_bible.md` §6.1) — Nyxara is playfully wicked toward outsiders and genuinely warm toward loyal Thalassa; zero coercion, zero undermining of their bond.
- **Comrades Variant (Platonic Parity — `T1`, 5 lines):**
  > **Nyxara** *(teasing, resting a hand lightly on Thalassa's shoulder)*: "So this is the famous Annex. Quaint—though I do approve of where you hung my ribbon, pet."
  > **Thalassa** *(confident, leaning warmly into Nyxara's touch)*: "Told you I kept the alcove tidy, Nyx. Commander Charlotte—try not to stare; she bites less under truce."
  > **Charlotte** *(neutral, formal nod)*: "Sovereign Nyxara. As long as the truce seal holds, the Alcove is open to your visits."
  > **Nyxara** *(teasing, clinking a glass against Thalassa's)*: "Such stiff manners! No wonder Thalassa missed drilling you. Enjoy your quiet night, Commander—I am borrowing my Arbiter until morning."
  > **Thalassa** *(teasing, grinning over her shoulder)*: "Same time in the ring tomorrow, Charlotte. Don't oversleep."
- **Optional Open-Romance / Polycule Variant (`T1` mandatory + optional `T2` overlay, gated by explicit Group/Open opt-in toggle & consent, 5 lines):**
  > **Nyxara** *(teasing, studying Charlotte with amused warmth)*: "Thalassa never lies to me, Commander. She told me you finally stopped apologizing for wanting things."
  > **Thalassa** *(confident, catching both Nyxara's hand and Charlotte's wrist lightly)*: "Relax, Charlotte. Everything on this table is above board—my brand, my loyalty, and who stays tonight."
  > **Charlotte** *(flustered, steady)*: "Only if every word of that truce is mutual, Nyxara."
  > **Nyxara** *(confident, genuine smile)*: "Always, little officer. Thalassa taught me how pleasant willing company can be—come inside and lock the alcove door."
  > *(Transitions to layered `annex.scene.thal_nyx_visit_t1` [mandatory covered `T1`] / optional `annex.scene.thal_nyx_visit_t2` [`dlc_t2`] with morning-after aftercare.)*

### Beat R5 — *Before the Fourth Door*

- **Phase:** Resident (Pre-Stage-4 Send-Off) · **Venue:** Sparring Hall · **Tier:** `T1`
- **Trigger (proposal):** `resident:thalassa` + R2 seen + ready to embark on Stage 4 (zero specifics about the Stage 4 boss).
- **Cast:** Thalassa (32), Charlotte (28).
- **Dramatic Turn:** Quiet pre-embark send-off as the squad prepares to face Stage 4 again.
- **Comrades Variant (Platonic Parity — `T1`, 4 lines):**
  > **Thalassa** *(confident, tapping Charlotte's shoulder)*: "You cleared my exam with the gloves off. Whatever waits past Stage 3, you are not walking in blind this time."
  > **Charlotte** *(confident, settling her peaked cap)*: "Thank you for the drills, Thalassa. From both halves of the squad."
  > **Thalassa** *(teasing, raising a fist)*: "Don't thank me yet—bring me back a win worth drinking to."
  > **Charlotte** *(neutral, crisp salute)*: "Count on it."
- **Optional Romance Variant (`T1`, 4 lines):**
  > **Thalassa** *(confident, hooking a finger gently under Charlotte's cap brim)*: "You hold that line for everyone else, Charlotte. Tonight, come back in one piece for me—and for everyone waiting in the Parlour."
  > **Charlotte** *(flustered, steady warmth)*: "Keep the salted kettle on in the Alcove. I intend to."
  > **Thalassa** *(teasing, soft grin)*: "Kettle's on, gloves are off. Go show Stage 4 what I taught you."
  > **Charlotte** *(confident, turning toward the gate)*: "Watch the board, Thalassa."

---

## 5. What Changes in Thalassa's Sparring Role & Barks

| Context | Stage 0 (Pre-Truce) | Stage 1 (Visiting Guest) | Stage 2 (Full Resident) |
| --- | --- | --- | --- |
| **Stage 1 Fight Framing** | Bitter Conservatory chief examiner testing an old squad she believes abandoned her. | Stern, proud sparring examiner drilling Charlotte's squad on truce passes. | Official **Scheduled Live-Fire Assessment** preparing the squad for Stage 4, escalating cleanly with **Ascension (`Exam Seals`)**. |
| **Free Warning & Field Note** | `"I only ever saw one of them."` + post-exam field note. | Preserved untouched for replay clarity. | Preserved untouched; higher Ascension adds extra examiner commentary. |
| **Hub Services** | None. | Periodic visitor barks + `G1`–`G4` truce beats; zero shop/room upkeep. | **Arbiter Drills** in Sparring Hall (Brace timing, Charge mitigation, Allure discipline) + **Ascension Briefing Barks** + Preferred Decor vignette + Nyxara truce visits. |
| **Duo Boss Hook (GDD §6)** | Standard high-Ascension Nyxara + Thalassa encounter. | Framed as Nyxara testing the truce firsthand. | Framed as the full-strength Liaison Exam — both lovers holding nothing back so the squad survives Stage 4. |

### Sample Post-Truce Stage 1 & Hub Sparring Barks (Draft Only — Not in `strings.csv`)

| Proposed Key | Tier | Moment | Draft Line |
| --- | --- | --- | --- |
| `ui.annex.thalassa.guest.1` | `T0` | Guest greeting (Sparring Hall) | `"Truce pass is good until midnight. Show me your last hand."` |
| `ui.annex.thalassa.guest.2` | `T0` | Guest post-loss encouragement | `"Good. You survived the mistake—now fix the turn before it."` |
| `ui.annex.thalassa.resident.1` | `T0` | Resident greeting (Arbiter's Alcove) | `"Alcove door's open. Kettle's hot, and the ring is swept."` |
| `ui.annex.thalassa.resident.2` | `T0` | Resident Ascension briefing | `"Higher Exam Seals mean I stop calling my shots early. Bring block."` |
| `ui.annex.thalassa.resident.3` | `T0` | Resident Nyxara dispatch note | `"Nyxara sent wine and a reminder not to go easy on you. Fair deal."` |
| `ui.annex.thalassa.exam.start` | `T0` | Post-truce Stage 1 fight start | `"Gloves off, Commander. Show me you are ready for the fourth door."` |
| `ui.annex.thalassa.exam.brace` | `T0` | Post-truce Phase 2 Brace | `"Read the Brace, Charlotte. Don't burn Climax into iron."` |
| `ui.annex.thalassa.exam.defeat` | `T0` | Post-truce Stage 1 clear | `"Sharp finish. Same time next run—and push the Seal higher."` |

---

## 6. Art & Writing Production Needs (Staged Budget)

Split cleanly so Phase 1 (Guest) can ship lean while Phase 2 (Resident + Nyxara visits) builds on top without throwing away a single asset.

### 6.1 Art Needs

| Stage | Proposed Manifest ID | Tier | Asset Kind & Spec | Notes |
| --- | --- | --- | --- | --- |
| **Phase 1 (Guest)** | `annex.portrait.thalassa_truce` | `T1` | Bust portrait (`832×1344` → `360×576`), 4 expressions (`confident`, `teasing`, `neutral`, `warm`) | Cropped field jacket on shoulders, dogtags, violet scales visible, no high heels. |
| **Phase 1 (Guest)** | `annex.scene.thalassa_truce_t1` | `T1` | Layered 3:4 CG (`864×1152` or `1200×1600`) | Mandatory standalone `T1` base for Beat G4 (*One Drink Before Midnight*). |
| **Phase 1 (Guest)** | `annex.scene.thalassa_truce_t2` | `T2` | Optional DLC overlay (`dlc_t2`, same composition) | Backed 1:1 by `annex.scene.thalassa_truce_t1`; never required to progress. |
| **Phase 2 (Resident)** | `annex.bg.arbiter_alcove_l1` | `T0` | 1920×1080 room backdrop | Corner alcove annexed off the Sparring Hall; dull-steel rack, green-flame oil brazier, tea shelf. |
| **Phase 2 (Resident)** | `annex.prop.thalassa_plaque` | `T0` | Transparent decor overlay (`512×512`) | Dogtags & Scales plaque with Nyxara's crimson ribbon beside it (`decor:thalassa_plaque`). |
| **Phase 2 (Resident)** | `annex.idle.thalassa_alcove` | `T1` | Hub standing/seated idle (`360×576` still first) | Relaxed off-duty stance in Arbiter's Alcove (still first; clip optional later). |
| **Phase 2 (Resident)** | `annex.outfit.thalassa_offduty` | `T1` | Bond outfit variant (`T1` coverage) | Optional Annex off-duty field jacket look (`outfit:thalassa:offduty`). |
| **Phase 2 (Nyxara)** | `annex.portrait.nyxara_truce` | `T1` | Bust portrait (`832×1344` → `360×576`), 3 expressions (`teasing`, `confident`, `warm`) | Truce-visitor salon look (crimson/oxblood & black, `lore_bible.md` §9). |
| **Phase 2 (Nyxara)** | `annex.scene.thal_nyx_visit_t1` | `T1` | Layered 3:4 CG (`864×1152` or `1200×1600`) | Mandatory standalone `T1` base for Beat R4 (*Nyxara's Truce Visit*). |
| **Phase 2 (Nyxara)** | `annex.scene.thal_nyx_visit_t2` | `T2` | Optional DLC overlay (`dlc_t2`, same composition) | Backed 1:1 by `annex.scene.thal_nyx_visit_t1`; gated by Group + T2 toggles. |

### 6.2 Writing & Data Needs

| Stage | Deliverable | Estimated Volume | Dependencies |
| --- | --- | --- | --- |
| **Phase 1 (Guest)** | Beats `G1`–`G4` full scripts (Comrades + Optional Romance on `G4`) + ~12 post-truce Stage 1 sparring barks + ~6 guest hub barks | ~1,600–2,000 words | None (Stage 4 boss stays abstract *"Stage 4"* until owner locks boss brief). |
| **Promotion Gate** | Beat `TA` (*The Truce Assessment*) intro, exam barks, and Nyxara secondment pact | ~600–800 words | `room:sparring:l2` + Ascension 1+ (`rp-ascension@1`). |
| **Phase 2 (Resident)** | Beats `R1`–`R5` full scripts (incl. `R4` Nyxara Truce Visit Comrades + Open/Polycule variants) + ~18 resident/drill/Ascension barks | ~2,600–3,200 words | `room:arbiter_alcove:l1` added to `game/data/hub/annex_wings.json` once approved. |
| **Data Follow-Up (Later)** | Additive entry in `game/data/hub/annex_wings.json` (`arbiter_alcove` wing/sub-room, `thalassa` resident, `decor:thalassa_plaque`, `thalassa_truce` & `thal_nyx_visit` scene slots) | ~90 JSON lines | Owner sign-off on this beat sheet + Mistral's `rp_validate_hub` check. |

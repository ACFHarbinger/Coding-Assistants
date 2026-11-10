# Playtester Briefing

> **Target Audience**: External adult playtesters and cross-play evaluators<br>
> **Applicable Builds**: Prototype A (Allure) & Prototype B (Duelist Stance)<br>
> **Source Roadmap Section**: [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md) §3, §4

---

## 1. 18+ Adult Content Notice

**Project Rogue Play** contains adult themes and suggestive content. All participants must be at least **18 years of age** (or the age of legal majority in your jurisdiction). If you are uncomfortable with romantic, suggestive, or adult-themed media, please notify the facilitator; participation is entirely voluntary and you may withdraw at any time without question.

### Content Tiers & Boundaries (Roadmap §3)

The project adheres to a strict "one rules core, two presentation tiers" architecture:
- **T0 (Neutral assets)**: UI, frames and system elements with no adult content. A tag only; there is no clean version of the game.
- **T1 (Suggestive Base - Active in this Prototype)**: The base game presentation includes suggestive character portraits, flirtatious dialogue, costume shifts, and suggestive scene cards.
- **T2 (Explicit Adult - Separated Depot)**: Explicit illustrations and scenes are strictly reserved for a separable Steam Adults-Only DLC depot. **No T2 assets are included in this prototype build.**
- **Adult-by-Design Commitment**: All characters are designed, written, and depicted unambiguously as adults. No school settings, minor-coded traits, or non-consensual themes are permitted in any build.

---

## 2. What You Are Testing

You are playing early vertical prototypes of a desktop anime roguelike deckbuilder. We are testing two competing core mechanics to see which provides more strategic depth and moment-to-moment excitement:

### Prototype A: Allure Meter (P-A)
- **The Core Hook**: In addition to standard damage and block, combat features an **Allure meter** (0–10).
- Playing Allure cards builds tension towards distinct threshold bands. Crossing thresholds alters combat dynamics, triggers special intent changes, and enables high-impact "Climax" effects.
- **The Core Question**: Does managing this secondary meter feel like an engaging, high-stakes tactical decision, or an irrelevant distraction?

### Prototype B: Duelist Stance Weaving (P-B)
- **The Core Hook**: The duelist moves dynamically between two stances: **Composure** (defensive mitigation and precision) and **Abandon** (high-risk offensive bursts).
- Cards are two-faced; cards played in one stance flip into alternate capabilities or force stance transitions.
- **The Core Question**: Does weaving back and forth between stances create a satisfying rhythm of offense and defense?

---

## 3. Prototype Expectations

Please note that this is an early **grey-box gameplay prototype**:
- **Visuals**: Character and card art represent early concept sketches and placeholder assets (T1 presentation). Final commercial illustration and visual effects will come in later production phases.
- **Audio**: Sound effects and music are minimal or placeholder.
- **Focus**: We are specifically evaluating **card mechanics, tactical decisions, game flow, and whether you want to play another run**.

---

## 4. How to Run the Prototype

### Linux Standalone Export
1. Extract the provided archive (`rogue-play-linux.zip`).
2. Ensure the binary is executable:
   ```bash
   chmod +x rogue-play.x86_64
   ```
3. Run the game:
   ```bash
   ./rogue-play.x86_64
   ```
4. On the main menu:
   - Select **P-A Allure** to play Prototype A.
   - Select **P-B Stance** to play Prototype B.
5. In **Settings → Gameplay**, you will find display options, resolution scaling, and the local telemetry opt-in toggle.

### Facilitated Session
If you are playing in a guided or screen-shared session, the facilitator will configure the run order and record notes as you play.

# Playtester Briefing

> **Target Audience**:
> **Applicable Builds**: Prototype A (Allure) & Prototype B (Duelist Stance)<br>
> **Source Roadmap Section**: [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md) §3, §4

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

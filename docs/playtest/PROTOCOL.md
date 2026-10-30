# Playtest Session Protocol (Week 4)

> **Milestone**: Month-One Gate G4 (Week 4: 2–8 Nov 2026)<br>
> **Applicable Issues**: #44, #45<br>
> **Source Roadmap Sections**: [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md) §4 (Week 4), §6 (A/B and playtest protocol)<br>
> **Status**: Blank Template (No session has been run)

---

## 1. Study Design & Methodology

The Week 4 evaluation uses a **within-subject counterbalanced design** to compare Prototype A (Allure) and Prototype B (Stance):

1. **Within-Subject**: Every participant experiences both prototypes.
2. **Counterbalanced Order**: To mitigate learning and fatigue effects, half of the participants play Prototype A first (followed by Prototype B), while the other half play Prototype B first (followed by Prototype A).
3. **Run Volume**: Participants complete **3 complete runs** per prototype (6 runs total per tester).
4. **Target Headcount**:
   - **Internal Cross-Play**: Developers (U and P2) each play 3 runs of both prototypes.
   - **External Playtest**: 3 to 5 adult testers.
5. **Transparency**: Nothing adaptive runs hidden. Any dynamic difficulty or assist features are fully disclosed and switchable.
6. **No Synthetic Data**: Bot simulations (`rp_sim`, EXP-001) answer "is it broken?". Humans answer "is it fun?". Never populate tester logs with bot data.

---

## 2. Pre-Session Setup

Before the first run of any session, the facilitator must formulate and record the hypothesis and evaluation metric in the blanks below. If these are blank, the session has not officially started.

### Pre-Registered Hypothesis

```text
[                                                                              ]
[ Example: "Players will find Prototype A's Allure meter creates higher       ]
[ tension and replay desire than Prototype B's stance flipping."              ]
[                                                                              ]
```

### Pre-Registered Metric

```text
[                                                                              ]
[ Example: Median score on "I wanted another run" (target ≥ 4/5 per G4);      ]
[ proportion of testers who can articulate the hook in one sentence (≥ 3/5).  ]
[                                                                              ]
```

---

## 3. Participant Assignment Table

Assign participant slots and order *prior* to starting play. Do not alter assignment orders after observing gameplay. To preserve confidentiality, **never record real names, emails, or personal identifiers** in this table.

| Slot ID | Assigned Condition Order | P-A Runs Completed | P-B Runs Completed | Survey Completed | Bundle Collected |
| --- | --- | :---: | :---: | :---: | :---: |
| **Tester 01** | `P-A First` (P-A → P-B) | [ ] / 3 | [ ] / 3 | [ ] | [ ] |
| **Tester 02** | `P-B First` (P-B → P-A) | [ ] / 3 | [ ] / 3 | [ ] | [ ] |
| **Tester 03** | `P-A First` (P-A → P-B) | [ ] / 3 | [ ] / 3 | [ ] | [ ] |
| **Tester 04** | `P-B First` (P-B → P-A) | [ ] / 3 | [ ] / 3 | [ ] | [ ] |
| **Tester 05** | `P-B First` (P-B → P-A) | [ ] / 3 | [ ] / 3 | [ ] | [ ] |

*(Note: With an odd headcount of 5 testers, an exact 50/50 split is impossible; the pre-set 2/3 split must be locked before testing begins).*

---

## 4. Internal Developer Cross-Play Protocol

Per Roadmap §4 (Week 4), the core developers (U and P2) complete cross-play before or alongside external tester sessions:

- **Developer U**: Primary owner of P-A. Plays 3 runs of P-A, followed by 3 runs of P-B.
- **Developer P2**: Primary owner of P-B. Plays 3 runs of P-B, followed by 3 runs of P-A.
- **Documentation**: Record qualitative balance observations, mechanic clarity notes, and edge-case behavior in [`game/docs/playtest/cross-play.md`](../../game/docs/playtest/cross-play.md).

---

## 5. Post-Session Data Collection

After a participant completes their runs on both prototypes:

1. **Administer Survey**: Deliver [`SURVEY.md`](SURVEY.md) to the participant. Collect independent ratings for P-A and P-B.
2. **Collect Playtest Bundle**:
   - If using a developer build or automated machine:
     ```bash
     just playtest-bundle
     ```
     This exports `playtest-bundle.zip` containing `logs/godot.log`, opt-in `telemetry/*.jsonl`, sanitized `settings.cfg`, and `build_info.json`.
   - If manual collection is required from local storage (`user://`):
     - Linux: `~/.local/share/godot/app_userdata/Rogue Play/`
     - Windows: `%APPDATA%/Godot/app_userdata/Rogue Play/`
     - macOS: `~/Library/Application Support/Godot/app_userdata/Rogue Play/`
3. **Archive Data**: Store bundles and completed survey sheets under anonymous IDs (`tester-01`, etc.).
4. **Scoring**: Evaluate results against the Gate G4 pass criteria defined in [`SURVEY.md`](SURVEY.md).

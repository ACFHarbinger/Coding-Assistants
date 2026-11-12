# Owner Questions & Decisions Digest

> **Status**: One-page review digest for the project owner (U).
> **Rule**: Presents verified facts, code/commit citations, and recommended defaults. **Nothing is decided by coding assistants.**
> **Last Updated**: 2026-11-07 (Round RP-29)
> **Prepared by**: Gemini Code Assist

---

## 1. `advance`: Paper Prototype Dual Clause vs Digital Shared Primitive (#25, #36)

> **Decided 2026-11-07 (owner): keep `advance` as is.** The P-A card keeps `damage 9` plus `allure +1` and its current text. Caveat for EXP-001: a shared card feeds the meter in the P-A deck, so the +6.33 pp result includes it. Revisit if EXP-001 is rerun or the card set changes.

- **Context & Evidence**:
  - In [`docs/prototypes/PAPER-PROTOTYPE-CARDS.md`](../prototypes/PAPER-PROTOTYPE-CARDS.md), card #8 (`Advance`) was drafted with a dual hook clause:
    > *"Deal 9 damage. Gain 1 Allure on the duel meter (P-A) or flip stance if played from Composure (P-B face note)"*
    > *Note on Advance: for paper play, treat the second clause as flavor only on the shared card; each hook set has dedicated cards that touch Allure or stance.*
  - In [`game/docs/rules-v0.md`](../../game/docs/rules-v0.md#L20) §1.1 and §7 (row 20, owner accepted 2026-10-13), `Advance` was formally designated as one of the **12 shared primitives** common to both prototypes (alongside Strike, Block, Draw, Energy, Weak, Feint, Parry, Withdraw, Focus, Pressure, Recover).
  - However, in [`game/data/cards/p_a/advance.json`](../../game/data/cards/p_a/advance.json#L7-L17), the JSON still contains `{"type": "allure", "amount": 1}` with a `TODO` comment citing the paper prototype, and [`game/i18n/strings.csv`](../../game/i18n/strings.csv) retains the full dual-clause English string.
- **Problem**: In Prototype B (Stance), the Allure duel meter does not exist. Shared primitives are architecturally designed to behave identically across both prototypes without prototype branching logic.
- **Options**:
  - *Option A (Pure Primitive)*: Strip the Allure/Stance clause in digital. `Advance` deals 9 damage for 2 energy universally.
  - *Option B (Prototype-Branching Primitive)*: Keep the second clause active dynamically, requiring `rules_core` to evaluate hook subsystems on a shared card.
  - *Option C (Move to Hook Sets)*: Remove `Advance` from the shared 12 primitives and create separate P-A and P-B hook cards.
- **Recommended Default**: **Option A (Pure Primitive)**. Lock `Advance` as a pure 9-damage attack for 2 energy in the shared primitive catalog. Keep Allure and Stance manipulation strictly inside the 8 prototype-specific hook cards (P-A `escalate`, `break_point`, etc.; P-B `weave_strike`, `pivot`, etc.). Update `game/data/cards/p_a/advance.json` and `strings.csv` to remove the second clause once approved.

---

## 2. Android `CI` Workflow: Non-Official Gradle Wrapper Jar (#28G)

- **Context & Evidence**:
  - Every push to `main` and pull request touching `game/**`, `gradle/**`, or `justfile` runs `.github/workflows/ci.yml`.
  - The job fails in 14–18 seconds at `gradle/actions/setup-gradle@v6` with error: `At least one Gradle Wrapper Jar failed validation!` (e.g. GitHub Actions run `42335039123`, job `128289949487`).
  - As diagnosed by Mistral in RP-28G, [`gradle/wrapper/gradle-wrapper.jar`](../../gradle/wrapper/gradle-wrapper.jar) has SHA-256 `3119c0dd5fb89ad553b59d2064406ec83515f6834b2eec43e13b3d5b9ed23bf7` (committed in `b6c6ec5`, `Implementation-Version: 4.4.1`, 57,186 bytes).
  - The project's [`gradle/wrapper/gradle-wrapper.properties`](../../gradle/wrapper/gradle-wrapper.properties) points to Gradle 8.7 (`gradle-8.7-bin.zip`), whose official wrapper jar checksum is `cb0da675...` (43,453 bytes). The committed jar matches no official Gradle release.
  - Per [`.agent/AGENTS.md`](../../.agent/AGENTS.md) §3: *"The Android client under android/ is dormant until after 1.0. Do not extend it as part of normal work."*
- **Problem**: Remote CI remains permanently red on every push despite green native game test suites.
- **Options**:
  - *Option A (Make Dispatch-Only)*: Change `.github/workflows/ci.yml` trigger from `push`/`pull_request` to `workflow_dispatch:`.
  - *Option B (Exclude Game Paths)*: Remove `game/**` and `justfile` from the path filter in `ci.yml`.
  - *Option C (Bypass Check)*: Set `validate-wrappers: false` in the setup-gradle action (**Rejected** for supply-chain security).
  - *Option D (Regenerate Jar)*: Run `gradle wrapper --gradle-version 8.7` locally and commit the official binary.
- **Recommended Default**: **Option A (Make Dispatch-Only)**. Convert `.github/workflows/ci.yml` to `workflow_dispatch:` so the dormant Android build does not run on desktop game commits. When Android is revived post-1.0, regenerate the wrapper officially via `gradle wrapper --gradle-version 8.7`.

---

## 3. Remaining Dependency Alerts Requiring Major SemVer Bumps (RP-28F, RP-29F)

- **Context & Evidence**:
  - Dependabot originally reported 24 open alerts. Following safe patch-level lockfile bumps by Mistral in RP-28F (`c9ff3d6`) and RP-29F (`3180e3a`, bumping `vite` 6.4.4 → 6.4.5), 17 alerts (including all 6 HIGH severity) have been resolved.
  - Fresh query `gh api repos/ACFHarbinger/Project-Rogue-Play/dependabot/alerts?state=open` confirms **7 alerts remain** (5 Medium, 2 Low, 0 High):
    1. `minimatch` (≥7 <11.0.1 → 11.0.1; alerts #127, #129, #131 in root, `dashboard/`, `docs/dashboard/`): Blocked because parent packages (`@typescript-eslint/typescript-estree`, `typedoc`, `@ts-morph/common`) specify `^10.x`.
    2. `glob` (≤14.0.1 → 14.0.2; alert #130 in root): Blocked because `@joshwooding/vite-plugin-react-docgen-typescript` specifies `^13.0.1`.
    3. `katex` (<0.18.2 → 0.18.2; alert #52 in root): Blocked because `mermaid` pins `^0.16.45`.
    4. `deepmerge` (alert #92 in `docs/dashboard/`): GHSA-gcqx-w48m-w2h4 lists no patched release (npm registry latest is 4.3.1).
    5. `glib` (<0.20.0 → 0.20.0; alert #128 in `dashboard/src-tauri/Cargo.lock`): Blocked because `gtk3-rs` crates require `^0.18`.
- **Problem**: Resolving these alerts requires breaking major version upgrades or unmaintained third-party parent package overrides.
- **Recommended Default**: **Keep documented and monitor**. Do not use `npm audit fix --force` or manual overrides that break build parity. Review when upstream parent maintainers release updated major releases.

---

## 4. Status Refresh of Stale / Completed Items in `OWNER-TODO.md` (#32, #65)

- **Context & Evidence**:
  - Audit of [`docs/playtest/OWNER-TODO.md`](OWNER-TODO.md) against repo commit history up to `e6eb900`:
    - **Issue #36 (Card JSON schema validator & tooling)**: Listed as `In review`. Real status: `card_check.py` (RP-28A), `card_new.py` (RP-28B), authoring guide `card_authoring.md` (RP-28D), end-to-end add-a-card workflow (RP-28E), and hermetic allow-listed offline tests (RP-29A) have landed and pass cleanly on bare runners (`3c6d24c`). **Ready to close**.
    - **Issue #25 (Rules v0 & content tiers)**: Listed as `In review`. Rules v0 and the card authoring guide are in the tree. **Owner, 2026-11-12:** the content-tier rule in `rules-v0.md` §5 changed (explicit content is in the Steam/PC base game and may affect gameplay). Issue #25 was not closed or edited. Do not treat the old DLC-only wording as settled.
    - **Issue #41 (EXP-001 Allure decision)**: Listed as `In review`. Experiment analysis complete (+6.33 pp advantage, 30.3% divergence). **Ready to close**.
    - **Issue #45 (Playtester builds & telemetry)**: Build stamp (`1d6a407`), first-run age notice (`6ca26ac`), and Linux export workflow (`056f6bb`) shipped. Windows toolchain open.
    - **Concept Art Locks (PRs #78–#88)**: Cursor merged 11 PRs locking concepts for 12 cards (`strike`, `block`, `draw`, `energy`, `weak`, `feint`, `advance`, `afterglow`, `break_point`, `escalate`, `weave_guard`, `weave_strike`). 16 prototype cards remain without concepts.
- **Recommended Default**: Have team lead (Claude) update Project 34 board for **#36 and #41** when those are actually done. **#25** stays for the owner: the 12 November 2026 content-tier decision affects it, and this file does not close it. Register concepts from PRs #78–#88 in tracking tables.

---

## 5. UI Keyword Tooltips on Hand Cards and Inspector (RP-29B Decision, #64)

- **Context & Evidence**:
  - In Round RP-29B, Grok investigated [`docs/design/ui_layout_v0.md`](../design/ui_layout_v0.md) §3.1 item 2:
    > *"Card effect text expands to show full keyword tooltips (e.g., Weak definition, Climax mechanics)."*
  - Grok halted and posted a blocker question on the bus: `ui_layout_v0.md` defines no keyword definitions dictionary, no inspector tooltips, no intent badge tooltips, and no visual mechanism for "expanding" text. Implementing any of these without owner input would invent gameplay mechanics.
- **Options**:
  - *Option A (Inline Card Expansion)*: Hovering or focusing a card expands its inline effect text to show definitions for the two established keywords: Weak ("deal 25% less for 2 of their turns") and Climax ("Enemy skips next intent; Allure drops to 5"). Inspector remains a breakdown pane.
  - *Option B (Dedicated Tooltip Popups)*: Build a second tooltip system that displays floating keyword cards beside the hovered card or inspector.
  - *Option C (Defer Tooltips)*: Keep keyword hover tooltips deferred until Month 2 polish.
- **Recommended Default**: **Option A (Inline Card Expansion)**. Implement inline effect text expansion on hand cards for Weak and Climax only. Keep inspector as a structured breakdown pane. Any new player-facing text must be added to `game/i18n/strings.csv`.

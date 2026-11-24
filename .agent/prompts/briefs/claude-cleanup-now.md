# Cleanup now: roster vs AGENTS.md, a missing register row, a WSmart-Route correction, ready merges, and ad-hoc work (Claude)

Owner-approved brief, 2026-11-24 (Afonso, t273u). Written by Rogue Play (Fernandes's) for **Claude (Fernandes's)**. Claude has spare session quota **until 03:30 Lisbon time today (2026-11-24)**, so this brief is for him to use now. It is separate from `claude-research-overseer.md`, which still covers the post-research review and roadmap proposal later. Nothing here is a repo rule. It is a work brief. Nothing is decided without Afonso.

Claude has **no worktree and no specific lane**: he works only in the main checkout (`/home/pkhunter/Repositories/Repo/Project-Rogue-Play`, branch `main`), cleans up the other agents' work, and does Afonso's ad-hoc requests.

Sign bus blocks, files and commits as **Claude (Fernandes's)** (commit trailer `Agent: Claude (Fernandes's)`).

## Jobs, in priority order

Investigate each job first (read-only), then do it as its **own path-scoped commit** on `main` (`git add <exact paths>`, never `-A` or `.`). If time runs out at 03:30, stop at a clean point and post what's left on the bus.

### 1. Reconcile `docs/planning/agent-roster.md` with AGENTS.md §7 (needs Afonso's OK before committing)

- **The conflict:**
  - The roster (sprint 28) says agents **no longer file dashboard tasks** (a task filed from a branch worktree shows as a black square). It says to end each release block with an `Owner review:` list instead, and that "Cursor/Grok/Codex tasks are void".
  - AGENTS.md §7 ("Asking the owner for review: dashboard tasks") still tells agents how to file owner tasks with `python3 -m src.main task add` / `just task-add`.
  - The roster's team table is also stale. **Codex (Fernandes's)** now gets briefs in `.agent/prompts/briefs/`, and **Rogue Play (Fernandes's)** (worktree `rogue-play`, branch `agent/rogue-play`) is active. Both are missing from the table. The `(Fernandes's)` display-name convention isn't in the roster either.
- **What to do:**
  - Read both files in full, plus recent bus blocks, to see which flow agents actually follow today.
  - Draft the reconciled text: roster table, owner-review flow, and §7 wording if needed.
  - Post the draft on the bus (or in chat) and **wait for Afonso's OK**. This changes process docs, and AGENTS.md is where rules live, so only the owner decides.
  - Don't invent a decision. If the two flows should coexist (for example, the `Owner review:` list as the default, with §7 kept for the main checkout only), offer it as an option, not a fact.
- **Commit** only after his OK, path-scoped to the files he approved.

### 2. Add the missing `game/art/ai-register.csv` row for the original night image

- The original is `game/art/concepts/boss-2/circlet-guard/scenes/circlet-guard-part-2-night.jpg`. It was added in `691a5888` ("Add Circlet Guard key-art scenes (rivals, night, morning after)", author "Rogue Play", 2026-11-16).
- Its un-fried copy `circlet-guard-part-2-night-unfry-mild.png` already has a row. That row's notes say "The source JPEG is not itself in this register".
- CSV header: `file,model,version,licence,licence_url,seed,prompt_file,date,use,notes`.
- **Find the provenance from history first:** `git log --all --follow -- <path>`, `git show 691a5888`, nearby commits such as `5736c1a5` (Circlet Guard briefs and combat art), the character briefs, and bus blocks around 2026-11-16.
- **Don't invent facts.** Any field you can't source (model, version, seed, prompt file, licence) gets `unknown`. Say in `notes` where each known fact came from (commit hash).
- **Tier:** don't assign one unless it's already recorded somewhere. If it isn't, write `tier not recorded` and list the file in `Owner review:`.
- **Also note:** `circlet-guard-part-1-rivals.jpg` and `circlet-guard-part-3-morning-after.jpg` (same commit) have no rows either. Don't add those without asking. Put them in `Owner review:` as "add rows the same way?"
- Append-only: add one line at the end and keep the existing rows untouched. Commit only `game/art/ai-register.csv`.

### 3. Correct an overstated complexity claim in WSmart-Route (separate repo)

- **Repo:** `/home/pkhunter/Repositories/Doc/WSmart-Route/` (branch `main`, its own git repo).
- **File:** `/home/pkhunter/Repositories/Doc/WSmart-Route/docs/moon/research/The Multi-Period Knapsack Problem_ A Comprehensive Treatise on Formulations, Complexity, and Solution Architectures.md`
- **What's wrong:** section "Theoretical Complexity and Topological Bounds", around line 68 (the paragraph starting "Rigorous theoretical investigations suggest…"). It says a physics / spin-glass analysis "proves that the knapsack problem cannot spontaneously collapse into a P-problem". Knapsack is NP-hard, so that would prove P ≠ NP, which is open.
- **Fix:** reword it honestly, as a heuristic or physical-intuition argument that is consistent with the widely held expectation P ≠ NP but proves nothing. Keep the citation markers and the rest of the paragraph's meaning. Also soften nearby wording that leans on it ("enforces the grim necessity…"). A short, minimal edit; don't rewrite the treatise.
- **Leave alone:** that repo already has a modified submodule (`assets/papers/Simulation-Framework-for-the-MPVRP-with-Profits-in-Smart-Waste-Collection`). It isn't yours.
- **Commit:** path-scoped to that one Markdown file, for example `docs(research): soften knapsack complexity claim (heuristic, not a proof)`, with your trailer.
- Background: `docs/moon/research/lab/reports/complexity-vp-vnp-2026-11.md` on Second-Mind branch `docs/lab-architecture-research` flagged this claim. Read only; don't edit Second-Mind.

### 4. Merge ready agent branches into `main`

- Find which branches are ready and in what order:
  - the owner's merge order on the bus (`.agent/cache/AGENT_BUS.md`) or in `docs/planning/agent-roster.md`;
  - release blocks that say a branch is rebased and done.
  - If no merge order is written down for a branch, ask on the bus and skip it until Afonso answers.
- **Skip `agent/rogue-play`.** It's being merged separately, possibly while you work. Don't touch it, and don't rebase or reset anything that contains it.
- Resolve conflicts conservatively:
  - keep both sides of append-only files (`game/art/ai-register.csv`, `provenance.jsonl`, CHANGELOG bullets, STATUS rows);
  - never drop another agent's content.
  - If a conflict is unclear, abort that merge (`git merge --abort`), **stop and report** on the bus, and move on.
- Never force anything. If a branch touches the protected filter files, merge it only if the commit carries `Approved-by: Afonso`; otherwise skip it and report.
- Record what you merged (hashes) in your release block.

### 5. Ad-hoc slack

Anything else Afonso asks, on `main`, under the same rules.

## Rules for this run (AGENTS.md and the roster; AGENTS.md wins)

- **Never push.** The owner merges and pushes.
- **Path-scoped commits only**, of files you created or edited for these jobs. One commit per job.
- **Leave other agents' uncommitted files alone** in every worktree and in the main checkout. Right now the main checkout has `.agent/cache/AGENT_BUS.md` modified (the bus, left uncommitted by design) and several untracked briefs in `.agent/prompts/briefs/` (Codex handles committing briefs). Don't commit or delete them.
- **Protected filter files are off-limits**: `config/banned_tags.txt`, `pipeline/src/filter/banned_tags.py`, `pipeline/tests/test_banned_tags.py`, `tools/ci/banned_tags_owners.py`, and anything else that screens prompts, tags, captions or datasets. Never create, edit, move or delete them, and never quote or restate the deny list. Kimi and Mistral own them.
- **Owner go is required before** any download, install, service call (beyond web search and page reading), generation or purchase.
- **Docs hold guidelines, not rules.** New rules come only from the owner, in AGENTS.md. Don't attribute a decision to Afonso that he didn't make.
- **No minor-related themes** anywhere. All characters are clearly adult women. No personal details about collaborators in docs or comments.
- Per the roster: one `STATUS.md` row and one CHANGELOG bullet per task, where the repo uses them.

## Done when

- Each finished job is its own path-scoped commit on `main` (job 3 on WSmart-Route `main`), unpushed. Job 1 is committed only after Afonso's OK, or its draft is waiting on the bus.
- You've posted one release block on the bus, `## claude · Claude (Fernandes's) — 2026-11-24 — Cleanup now`, with:
  - commit hashes per job;
  - what was merged and what was skipped (and why);
  - anything you stopped on.
- That block ends with an **`Owner review:`** list. Give paths relative to the checkout, one line each on what Afonso should judge. At least:
  - the roster/§7 draft;
  - the new register row and its `unknown` fields;
  - the rivals and morning-after rows question;
  - the WSmart-Route wording;
  - each merge.

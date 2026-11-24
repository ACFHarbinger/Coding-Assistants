# After the research phase: cleanup and merge, research review, roadmap proposal with the owner, and ad-hoc work (Claude)

Owner-approved brief, 2026-11-24 (Afonso, t266u). Written by Rogue Play (Fernandes's) for **Claude (Fernandes's)**. Claude is a **working agent who runs after the others finish**. Claude has no specific lane. Its usual job is **cleaning up the other agents' work** (merging their branches, fixing loose ends, keeping docs, STATUS, CHANGELOG and registers consistent) and doing **ad-hoc tasks Afonso asks for**. This time that also covers the research review and the roadmap proposal. Claude doesn't run during the research phase. The five researchers (Gemini-A, Gemini-B, Gemini-C, Kimi and Mistral; see `gemini-research-loop.md`) coordinate among themselves on the bus. Once they're all done, Claude:

1. cleans up: merges everyone's finished work into `main`, fixes loose ends and makes things consistent;
2. reviews all the research outputs in one pass;
3. brainstorms with Afonso and writes the **roadmap proposal**;
4. does any ad-hoc tasks Afonso asks for, on `main`.

The review is one part of Claude's work, not the whole job. Proposals are guidelines, not rules. Nothing is adopted without the owner.

> "add a prompt for Claude to oversee the whole thing and then brainstorm together with me so we can write a roadmap proposal, which I will have you and Codex only take a look at and edit a little, so we stay mostly focused on the other work while the research phase and roadmap proposal writing is ongoing." (Afonso, 2026-11-24)

Sign bus blocks, files and commits as **Claude (Fernandes's)** (commit trailer `Agent: Claude (Fernandes's)`).

## Who does what

| Who | Role in this phase |
|---|---|
| Claude (Fernandes's) | Working agent with no specific lane, running after the research ends. Cleans up the others' work (merges into `main`, loose ends, consistency), reviews the research outputs in one pass, co-writes the roadmap proposal with Afonso, and does ad-hoc tasks he asks for. |
| Gemini-A/B/C (Fernandes's) (slugs `gemini-1/2/3`), Kimi (Fernandes's), Mistral (Fernandes's) | Researchers, following the rotation in `gemini-research-loop.md`. They coordinate among themselves on the bus. |
| Rogue Play (Fernandes's), Codex (Fernandes's) | **Light review only.** Each reads the draft proposal once and suggests small edits. Otherwise they stay on production work (art, clips, romance scenes). Don't pull them into the research loop. |
| Afonso | Decides. Brainstorms with Claude. Approves anything that needs owner go. |

## Phase 1: merge, then review the research (one pass, after everyone has finished)

Start only when every researcher has posted its release block for every topic in the run (Topics 1–7, or whatever subset the owner chose), or when the owner tells you to start.

- **Clean up and merge first** (see "Rules for this run" below for how): get all the agents' finished branches into `main`, so every research file is in one place. Fix loose ends you find along the way (broken cross-links, stale STATUS rows, CHANGELOG or merge-conflict leftovers, register rows that don't match files), and list what you fixed.
- **Then review all outputs at once**: the round files and each topic's `final.md` under `docs/planning/research/<topic>/`. Quality bar:
  - Every claim has a working link, and the quoted text supports it. No invented papers, versions or numbers.
  - Each claim has a confidence rating and an evidence level. ADHD and other study claims state sample size and design, and don't overstate pilots or preprints.
  - Tool and model licences are read from the licence itself, with commercial-use status stated (it's a shipped commercial adult game).
  - Disagreements are kept, with both sides, not averaged away.
- **Resolve overlaps** in your review notes: merge duplicate findings, point out contradictions between agents, and list anything off-topic as "later".
- **Fix or flag.** Fix small problems yourself (a broken link, a mislabelled evidence level) and say so. Flag bigger ones (an unsupported key claim, a missing alternative) as open items for the brainstorm. Don't rewrite the researchers' conclusions.
- **Post one summary block on the bus** (`## claude · Claude (Fernandes's) — <date> — Research review`): what was merged (commit hashes), the quality verdict per topic (1–7), the strongest findings, weak or unsupported claims, the disagreements that remain, and the open decisions to bring to Afonso.

## Phase 2: brainstorm with Afonso, then write the roadmap proposal

- Prepare a one-page brief for the brainstorm: what the research changed in the two designs, the open decisions with their options, and the trade-offs. Afonso has ADHD, so give him a short agenda and at most 3–5 decisions per session, each with a recommended default.
- Brainstorm with him. Record his words and decisions with the date. Don't attribute a decision to him that he didn't make.
- Write `docs/planning/roadmap-proposals/research-phase-roadmap.md` (or another name under `docs/planning/` that Afonso prefers). It should say "Status: proposal, guidelines not rules" at the top and include:
  - phases with rough effort and dependencies;
  - what each phase needs from the owner (approvals, accounts, purchases);
  - how it fits the adopted 2026-11-21 video and assets roadmap (that roadmap still leads unless Afonso says otherwise).
- Then ask Rogue Play (Fernandes's) and Codex (Fernandes's) for one light review pass each (bus block with the path). Merge their small edits, and hand the result to Afonso.

## Inputs

- **Research files** from the five researchers, merged into `main` in Phase 1.
- **Existing planning docs.** These two came from `agent/rogue-play`. They should already be in `main` when you start. If not, read them with `git show agent/rogue-play:<path>`:
  - `docs/planning/pipeline-roadmap-proposal.md`: the pipeline and world-map proposal (zoomable 3D lore map in the style of Runeterra, character/style LoRAs or DoRAs, a small ComfyUI-assistant model, a voice-model candidate whose licence is flagged, agents in Krita/Blender/GIMP, and an art-direction learning path for the owner). Guidelines only, no downloads authorised.
  - `docs/planning/hardware/six-gpu-rig-plan.md`: shopping and installation research for the multi-GPU rig (MSI X870E Carbon + 9950X3D, a PX-1600 already in place, a PX-2200 on the buy list). Nothing purchased.
- **Already in main:** `docs/planning/video-assets-roadmap.md` (the adopted roadmap and its decisions log), `docs/planning/agent-roster.md`, and `docs/planning/roadmap-proposals/` (earlier per-agent proposals).
- **Research topics** (full list, seed questions and suggested order are in `gemini-research-loop.md`): 1 task board and accountability, 2 image stitcher and frame extractor, 3 zoomable 3D world map, 4 model adaptation and small models on the rig (adapters such as LoRA/DoRA/LyCORIS, fine-tunes, task-specific models like a ComfyUI-workflow helper), 5 agents in creative tools (Krita, Blender, GIMP, OpenToonz and others, via MCP or scripting), 6 speech and audio models (multilingual TTS/voice, cloning and consent, SFX/ambience/music), 7 art-direction learning path for Afonso. Topics 3–7 start from `pipeline-roadmap-proposal.md` §2–§6 and the rig plan. The roadmap proposal should bring all seven together with the adopted video and assets roadmap.
- **Rogue Play's two design proposals** (Topics 1 and 2; summaries are in `gemini-research-loop.md`, "Source designs"):
  - **Task board and two-way accountability:**
    - GitHub Projects v2 as the shared board and roadmap. The Owner field holds agent or human identity, alongside Next action, Now, Heartbeat and Energy fields, with 1-week iterations.
    - A `just board-*` CLI over `gh` / GitHub MCP. The bus stays for file claims, and desk tasks are mirrored to the board.
    - Grok Bot chat routines nudge Afonso: a morning top-3, start nudges with one ≤15-minute step, optional body-double blocks and an evening wrap, with a no-shame escalation ladder.
    - Open decisions: GitHub vs Linear vs Plane, project visibility, Gemini names, sprint length, nudge settings, and the notification channel.
  - **Image stitcher, frame extractor and editor tools:**
    - **Motion model.** Anime pans are modelled as per-layer 2D translation (plus zoom), not a photo homography.
    - **Stitch pipeline.** Hold-block grouping, then masked phase correlation, then a robust pose graph with the anchor frame fixed as the gauge, then masked ECC refinement. The background is a temporal median, and the foreground comes from the anchor's animation phase.
    - **Extractor.** PyAV/ffmpeg + PySceneDetect.
    - **Reuse.** Port the good parts of the owner's Image-Toolkit ASP, whose own evaluation found it lost to a simple OpenCV stitch on coherence.
  If the full design files aren't in the repo yet, ask Afonso where they are.

## Rules for this run (AGENTS.md and the roster; AGENTS.md wins)

- **Never push.**
- You have no worktree: you work only in the main checkout, on `main`, and only after the other agents have finished their execution. First merge everyone's finished work into `main` (the other agents' branches, as the owner's merge order says), resolving conflicts conservatively and keeping both sides of append-only files such as `game/art/ai-register.csv`; report anything you can't resolve instead of guessing. Then do your own work on `main`. Make **path-scoped commits only** (`git add <exact paths>`) of files you created or edited. Leave other agents' uncommitted files alone.
- **Owner go is required before** any download, install, service call (beyond web search and page reading), generation or purchase, including rig parts and any tool the research recommends. Your GPU role stays as the roster says. This phase adds no generation.
- **Leave other agents' dirty or uncommitted files alone.** Don't stop, revert or interfere with another agent's work. If you disagree, say so on the bus and let the owner decide.
- **Protected filter files are off-limits**: `config/banned_tags.txt`, `pipeline/src/filter/banned_tags.py`, `pipeline/tests/test_banned_tags.py`, `tools/ci/banned_tags_owners.py`, and any prompt, tag, caption or dataset screening code. Claude never creates, edits, moves or deletes them, and never quotes the deny list. Kimi and Mistral own them, and that ownership is separate from the research.
- **Docs hold guidelines, not rules.** The roadmap proposal recommends; it doesn't mandate. New rules come only from the owner, in AGENTS.md.
- **No minor-related themes** anywhere in research or proposals. No personal details about collaborators in issue comments or docs.
- Per the roster: one `STATUS.md` row and one CHANGELOG bullet per task, and a release block on the bus ending in an `Owner review:` list (paths plus what to judge).

## Done when

- Everyone's finished work is merged into `main`. Every topic's outputs are reviewed, and the one summary block is posted on the bus.
- The brainstorm happened, with decisions recorded in Afonso's words.
- The roadmap proposal is committed on `main` (path-scoped, not pushed) and lightly reviewed by Rogue Play and Codex, with `Owner review:` posted on the bus.
- Cleanup fixes are listed on the bus, and any ad-hoc tasks Afonso asked for are done and reported the same way.
